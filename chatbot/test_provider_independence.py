"""
Comprehensive Test Suite for Provider-Independent Self-Hosted LLM Architecture.

Covers Modes A/B/C, startup validation, failover (429 / model removal / outage / both failed),
reasoning trace stripping, concurrency queueing & backpressure, cache isolation across providers,
protected diagnostics security, and structured-query LLM bypass.
"""
import asyncio
import json
import os
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient

CHATBOT_DIR = Path(__file__).resolve().parent
if str(CHATBOT_DIR) not in sys.path:
    sys.path.insert(0, str(CHATBOT_DIR))

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("LIVE_WEB_ENABLED", "false")

import config
from llm_provider import (
    AllProvidersFailedError,
    BoundedProviderGate,
    LLMManager,
    LLMResponse,
    LLMSettings,
    ManagedChatLLM,
    OllamaProvider,
    ProviderError,
    StreamingThinkFilter,
    VLLMProvider,
    get_llm_manager,
    reset_llm_manager,
    strip_reasoning_traces,
)
import main as chatbot_main


def _mock_ollama_transport(reply_text: str = "MLRIT offers B.Tech and PG programs in Dundigal.", think_text: str = "internal cot should stay hidden", status_code: int = 200, fail_connect: bool = False):
    def handler(request: httpx.Request) -> httpx.Response:
        if fail_connect:
            raise httpx.ConnectError("Simulated Ollama offline", request=request)
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": "gpt-oss:20b",
                            "size": 13780000000,
                            "digest": "abc123def456",
                            "details": {"family": "gptoss", "parameter_size": "20.9B", "quantization_level": "MXFP4"},
                        }
                    ]
                },
            )
        if request.url.path == "/api/ps":
            return httpx.Response(
                200,
                json={"models": [{"name": "gpt-oss:20b", "size": 13780000000, "size_vram": 7200000000}]},
            )
        if request.url.path == "/api/chat":
            if status_code != 200:
                return httpx.Response(status_code, text=f"Simulated error {status_code}")
            body = json.loads(request.content.decode("utf-8"))
            if body.get("stream"):
                lines = [
                    json.dumps({"message": {"role": "assistant", "content": "<think>secret chain</think>"}, "done": False}),
                    json.dumps({"message": {"role": "assistant", "content": reply_text}, "done": True}),
                ]
                return httpx.Response(200, text="\n".join(lines) + "\n")
            return httpx.Response(
                200,
                json={
                    "message": {"role": "assistant", "thinking": think_text, "content": reply_text},
                    "prompt_eval_count": 120,
                    "eval_count": 24,
                    "eval_duration": 1_200_000_000,
                },
            )
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def _mock_vllm_transport(reply_text: str = "Verified response from vLLM.", status_code: int = 200):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "openai/gpt-oss-20b"}]})
        if request.url.path.endswith("/chat/completions"):
            if status_code != 200:
                return httpx.Response(status_code, text="vLLM error")
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"role": "assistant", "content": f"<think>hidden</think>{reply_text}"}}],
                    "usage": {"prompt_tokens": 90, "completion_tokens": 18, "total_tokens": 108},
                },
            )
        return httpx.Response(404)

    return httpx.MockTransport(handler)


class ProviderUnitAndModeTests(unittest.TestCase):
    def tearDown(self):
        reset_llm_manager(LLMSettings())

    def test_01_reasoning_trace_sanitization_and_streaming_filter(self):
        cleaned, stripped = strip_reasoning_traces("<think>secret CoT step 1</think>Final clean answer.")
        self.assertTrue(stripped)
        self.assertEqual(cleaned, "Final clean answer.")

        cleaned_h, stripped_h = strip_reasoning_traces(
            "<|channel|>analysis<|message|>hidden chain<|end|><|start|>assistant<|channel|>final<|message|>Official answer here.<|return|>"
        )
        self.assertTrue(stripped_h)
        self.assertEqual(cleaned_h, "Official answer here.")

        filt = StreamingThinkFilter()
        chunks = ["Hel", "lo <thi", "nk>should not leak", "</thi", "nk> world!"]
        visible = "".join(filt.feed(c) for c in chunks) + filt.flush()
        self.assertEqual(visible, "Hello  world!")
        self.assertNotIn("should not leak", visible)

    def test_02_startup_config_validation_rules(self):
        with patch.object(config, "LLM_MODE", "self_hosted"), \
             patch.object(config, "LLM_PRIMARY_PROVIDER", "groq"), \
             patch.object(config, "LLM_SECONDARY_PROVIDER", ""):
            res = config.validate_llm_config()
            self.assertFalse(res["valid"])
            self.assertTrue(any("self_hosted" in e for e in res["errors"]))

        with patch.object(config, "LLM_MODE", "self_hosted"), \
             patch.object(config, "LLM_PRIMARY_PROVIDER", "ollama"), \
             patch.object(config, "LLM_SECONDARY_PROVIDER", ""), \
             patch.object(config, "GROQ_API_KEY", ""), \
             patch.object(config, "OLLAMA_BASE_URL", "http://127.0.0.1:11434"):
            res = config.validate_llm_config()
            self.assertTrue(res["valid"])
            self.assertEqual(res["errors"], [])
            # Must NOT warn or require GROQ_API_KEY in self_hosted mode
            self.assertEqual(res["warnings"], [])

        with patch.object(config, "LLM_MODE", "invalid_mode"):
            res = config.validate_llm_config()
            self.assertFalse(res["valid"])

    def test_03_mode_b_self_hosted_ollama_never_calls_groq_and_hides_thinking(self):
        mgr = reset_llm_manager(
            LLMSettings(
                mode="self_hosted",
                primary_provider="ollama",
                secondary_provider="",
                groq_api_key="",  # Explicitly empty!
                ollama_base_url="http://127.0.0.1:11434",
                ollama_model="gpt-oss:20b",
            )
        )
        self.assertNotIn("groq", mgr._providers)
        self.assertEqual(mgr.resolve_provider_chain(), ["ollama"])
        ollama_prov = mgr._providers["ollama"]
        ollama_prov._http = httpx.Client(transport=_mock_ollama_transport("Local self-hosted answer."))

        health = mgr.get_health_summary(probe_local=True)
        self.assertEqual(health["llm_mode"], "self_hosted")
        self.assertTrue(health["llm_ready"])
        self.assertTrue(health["providers"]["ollama"]["model_installed"])

        resp = mgr.invoke([{"role": "user", "content": "Explain campus clubs"}])
        self.assertEqual(resp.provider, "ollama")
        self.assertEqual(resp.content, "Local self-hosted answer.")
        self.assertTrue(resp.reasoning_stripped)
        self.assertGreater(resp.tokens_per_sec, 0)

        streamed = "".join(mgr.stream([{"role": "user", "content": "Explain campus clubs"}]))
        self.assertEqual(streamed, "Local self-hosted answer.")
        self.assertNotIn("secret chain", streamed)

    def test_04_mode_c_failover_groq_429_and_model_removed_to_ollama(self):
        for exc in (
            RuntimeError("Error code: 429 - RESOURCE_EXHAUSTED (rate_limit_exceeded)"),
            RuntimeError("Error code: 404 - model_decommissioned: openai/gpt-oss-20b does not exist"),
        ):
            mgr = reset_llm_manager(
                LLMSettings(
                    mode="hybrid",
                    primary_provider="groq",
                    secondary_provider="ollama",
                    groq_api_key="gsk_test_dummy",
                    enable_failover=True,
                )
            )
            mgr._providers["groq"].invoke = MagicMock(side_effect=exc)
            mgr._providers["ollama"]._http = httpx.Client(
                transport=_mock_ollama_transport("Failover succeeded via self-hosted Ollama.")
            )
            resp = mgr.invoke([{"role": "user", "content": "Summarize MLRIT research centers."}])
            self.assertEqual(resp.provider, "ollama")
            self.assertIn("Failover succeeded", resp.content)
            diag = mgr.get_diagnostics(probe_providers=False)
            self.assertEqual(diag["metrics"]["failovers"], 1)

    def test_05_reverse_hybrid_vllm_to_groq_and_both_failed(self):
        mgr = reset_llm_manager(
            LLMSettings(
                mode="hybrid",
                primary_provider="vllm",
                secondary_provider="groq",
                groq_api_key="gsk_test_dummy",
                enable_failover=True,
            )
        )
        vllm_prov = mgr._providers["vllm"]
        vllm_prov._http = httpx.Client(transport=_mock_vllm_transport(status_code=503))
        mgr._providers["groq"].invoke = MagicMock(
            return_value=LLMResponse(content="Recovered via Groq backup.", provider="groq", model="openai/gpt-oss-20b", latency_ms=80.0)
        )
        resp = mgr.invoke([{"role": "user", "content": "Test reverse hybrid"}])
        self.assertEqual(resp.provider, "groq")

        # Now both fail
        mgr._providers["groq"].invoke = MagicMock(side_effect=RuntimeError("429 Too Many Requests"))
        with self.assertRaises(AllProvidersFailedError):
            mgr.invoke([{"role": "user", "content": "Both down"}])

    def test_06_vllm_provider_direct_and_concurrency_backpressure(self):
        prov = VLLMProvider("http://127.0.0.1:8002/v1", "openai/gpt-oss-20b")
        prov._http = httpx.Client(transport=_mock_vllm_transport("vLLM clean response"))
        h = prov.health_check()
        self.assertTrue(h["available"])
        self.assertTrue(h["model_installed"])
        r = prov.invoke([{"role": "user", "content": "hi"}], temperature=0.2, max_tokens=256, timeout=10.0)
        self.assertEqual(r.content, "vLLM clean response")
        self.assertTrue(r.reasoning_stripped)

        # Bounded queue & backpressure test: 1 active, max queue 1, 3rd thread hits queue_full immediately
        gate = BoundedProviderGate(max_concurrent=1, max_queue_size=1, queue_timeout=1.5)
        gate.acquire("ollama")
        results = []
        barrier = threading.Event()

        def waiter():
            try:
                gate.acquire("ollama")
                results.append("ok")
                barrier.wait(timeout=1.0)
                gate.release()
            except ProviderError as pe:
                results.append(pe.reason)

        t1 = threading.Thread(target=waiter)
        t2 = threading.Thread(target=waiter)
        t1.start()
        time.sleep(0.05)
        t2.start()
        time.sleep(0.05)
        barrier.set()
        gate.release()
        t1.join(timeout=2.0)
        t2.join(timeout=2.0)
        self.assertIn("queue_full", results)
        self.assertIn("ok", results)


class FastAPIEndToEndSwitchingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_cm = TestClient(chatbot_main.app)
        cls.client = cls.client_cm.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_cm.__exit__(None, None, None)
        reset_llm_manager(LLMSettings())

    def test_07_self_hosted_mode_e2e_and_structured_bypass(self):
        mgr = reset_llm_manager(
            LLMSettings(
                mode="self_hosted",
                primary_provider="ollama",
                secondary_provider="",
                groq_api_key="",
                enable_response_cache=False,
            )
        )
        mgr._providers["ollama"]._http = httpx.Client(
            transport=_mock_ollama_transport("Self-hosted campus answer generated locally.")
        )

        # Structured query MUST bypass LLM completely (zero LLM requests added)
        before_llm = mgr.get_diagnostics(probe_providers=False)["metrics"]["llm_requests"]
        syl_resp = self.client.post("/chat", json={"message": "R22 , III- 1 CSE", "session_id": "sh_syl_1"})
        self.assertEqual(syl_resp.status_code, 200)
        self.assertIn("/syllabus/cse-r22-syllabus.pdf", syl_resp.json()["answer"])
        after_syl_llm = mgr.get_diagnostics(probe_providers=False)["metrics"]["llm_requests"]
        self.assertEqual(before_llm, after_syl_llm)

        # Open RAG query uses local Ollama without Groq
        rag_resp = self.client.post(
            "/chat",
            json={"message": "Does MLRIT support student entrepreneurship?", "session_id": "sh_rag_1"},
        )
        self.assertEqual(rag_resp.status_code, 200)
        diag = mgr.get_diagnostics(probe_providers=False)
        self.assertEqual(diag["llm_mode"], "self_hosted")
        self.assertNotIn("groq", diag["providers"])
        self.assertGreaterEqual(diag["providers"]["ollama"]["metrics"]["successes"], 1)

    def test_08_both_providers_unavailable_returns_grounded_fallback(self):
        mgr = reset_llm_manager(
            LLMSettings(
                mode="hybrid",
                primary_provider="groq",
                secondary_provider="ollama",
                groq_api_key="gsk_test_dummy",
                enable_failover=True,
                enable_response_cache=False,
            )
        )
        mgr._providers["groq"].invoke = MagicMock(side_effect=RuntimeError("429 RESOURCE_EXHAUSTED"))
        mgr._providers["ollama"]._http = httpx.Client(transport=_mock_ollama_transport(fail_connect=True))

        res = self.client.post(
            "/chat",
            json={"message": "Tell me about B.Tech eligibility at MLRIT.", "session_id": "both_down_1"},
        )
        self.assertEqual(res.status_code, 200)
        ans = res.json()["answer"]
        self.assertGreater(len(ans), 40)
        self.assertNotIn("traceback", ans.lower())
        self.assertNotIn("gsk_", ans.lower())

    def test_09_diagnostics_security_and_health_contract(self):
        h = self.client.get("/health")
        self.assertEqual(h.status_code, 200)
        hdata = h.json()
        for key in ("status", "pdf_count", "vector_count", "llm_mode", "primary_provider"):
            self.assertIn(key, hdata)

        # Remote forwarded caller blocked when key unset
        blocked = self.client.get("/diagnostics", headers={"X-Forwarded-For": "203.0.113.50"})
        self.assertEqual(blocked.status_code, 403)

        # Direct loopback / testclient allowed when key unset, and zero secrets leaked
        ok_diag = self.client.get("/diagnostics")
        self.assertEqual(ok_diag.status_code, 200)
        dumped = json.dumps(ok_diag.json())
        self.assertNotIn("gsk_", dumped)
        self.assertNotIn("groq_api_key", dumped.lower())

        # When DIAGNOSTICS_API_KEY is configured, unauthenticated calls fail with 401
        with patch.object(chatbot_main, "DIAGNOSTICS_API_KEY", "secret-diag-token"):
            unauth = self.client.get("/diagnostics")
            self.assertEqual(unauth.status_code, 401)
            auth = self.client.get("/diagnostics", headers={"Authorization": "Bearer secret-diag-token"})
            self.assertEqual(auth.status_code, 200)

    def test_10_startup_without_groq_key_and_cache_isolation(self):
        import subprocess

        env = os.environ.copy()
        env["GROQ_API_KEY"] = ""
        env["LLM_MODE"] = "self_hosted"
        env["LLM_PRIMARY_PROVIDER"] = "ollama"
        env["HF_HUB_OFFLINE"] = "1"
        env["LIVE_WEB_ENABLED"] = "false"

        code = (
            "import config, llm_provider, main; "
            "assert config.LLM_MODE == 'self_hosted'; "
            "res = config.validate_llm_config(); "
            "assert res['valid'] and not res['warnings'], res; "
            "mgr = llm_provider.get_llm_manager(); "
            "assert mgr.resolve_provider_chain() == ['ollama']; "
            "assert 'groq' not in mgr._providers; "
            "print('BOOT_NO_GROQ_OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(CHATBOT_DIR),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("BOOT_NO_GROQ_OK", proc.stdout)

        # Verify cache isolation: LLM_ENABLE_RESPONSE_CACHE=False never caches LLM answers
        mgr = reset_llm_manager(
            LLMSettings(
                mode="self_hosted",
                primary_provider="ollama",
                enable_response_cache=False,
            )
        )
        mgr._providers["ollama"]._http = httpx.Client(transport=_mock_ollama_transport("First local LLM answer"))
        chatbot_main.assistant._response_cache.clear()
        r1 = self.client.post("/chat", json={"message": "What is the NAAC accreditation status and impact at MLRIT?", "session_id": "cache_iso_1"})
        self.assertEqual(r1.status_code, 200)
        self.assertIn("First local LLM answer", r1.json()["answer"])
        # Switch response from Ollama; since response caching for LLM is disabled, must NOT return stale answer
        mgr._providers["ollama"]._http = httpx.Client(transport=_mock_ollama_transport("Updated fresh local answer"))
        r2 = self.client.post("/chat", json={"message": "What is the NAAC accreditation status and impact at MLRIT?", "session_id": "cache_iso_2"})
        self.assertEqual(r2.status_code, 200)
        self.assertIn("Updated fresh local answer", r2.json()["answer"])
        self.assertNotIn("First local LLM answer", r2.json()["answer"])
        # Structured queries still cache safely
        r_det_1 = self.client.post("/chat", json={"message": "Who is Marri Laxman Reddy?", "session_id": "cache_det_1"})
        r_det_2 = self.client.post("/chat", json={"message": "Who is Marri Laxman Reddy?", "session_id": "cache_det_2"})
        self.assertEqual(r_det_1.status_code, 200)
        self.assertEqual(r_det_2.status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
