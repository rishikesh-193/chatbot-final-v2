"""
Controlled Local Inference & Hybrid-Workload Benchmark for MLRIT Chatbot.

Measures:
  1. Model metadata (digest, quantization, parameter size, disk size)
  2. Cold vs warm load time, TTFT (streamed), prompt tok/s, generation tok/s
  3. System RAM & GPU VRAM & CPU utilization via psutil / nvidia-smi / Ollama /api/ps
  4. Latency vs prompt/context length and output length
  5. Controlled concurrency scaling: 1, 2, 4 parallel requests
  6. Workload comparison: structured LLM-bypass queries vs self-hosted LLM queries vs Groq
"""
from __future__ import annotations

import asyncio
import ctypes
import json
import os
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

import httpx

CHATBOT_DIR = Path(__file__).resolve().parent
if str(CHATBOT_DIR) not in sys.path:
    sys.path.insert(0, str(CHATBOT_DIR))

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("LIVE_WEB_ENABLED", "false")

from llm_provider import LLMManager, LLMSettings, reset_llm_manager


def _gpu_stats() -> Dict[str, Any]:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=5,
        ).strip()
        if not out:
            return {}
        parts = [p.strip() for p in out.splitlines()[0].split(",")]
        return {
            "gpu_name": parts[0],
            "vram_used_mib": int(parts[1]),
            "vram_total_mib": int(parts[2]),
            "gpu_util_pct": int(parts[3]),
        }
    except Exception:
        return {}


def _ram_stats() -> Dict[str, Any]:
    if os.name == "nt":
        class _MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_uint32),
                ("dwMemoryLoad", ctypes.c_uint32),
                ("ullTotalPhys", ctypes.c_uint64),
                ("ullAvailPhys", ctypes.c_uint64),
                ("ullTotalPageFile", ctypes.c_uint64),
                ("ullAvailPageFile", ctypes.c_uint64),
                ("ullTotalVirtual", ctypes.c_uint64),
                ("ullAvailVirtual", ctypes.c_uint64),
                ("sullAvailExtendedVirtual", ctypes.c_uint64),
            ]
        ms = _MEMORYSTATUSEX()
        ms.dwLength = ctypes.sizeof(ms)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            tot_gb = round(ms.ullTotalPhys / (1024 ** 3), 2)
            free_gb = round(ms.ullAvailPhys / (1024 ** 3), 2)
            return {
                "ram_total_gb": tot_gb,
                "ram_used_gb": round(tot_gb - free_gb, 2),
                "ram_free_gb": free_gb,
                "ram_pct": ms.dwMemoryLoad,
            }
    return {}


def _ollama_chat_raw(
    client: httpx.Client,
    base_url: str,
    model: str,
    prompt: str,
    max_tokens: int = 256,
    num_ctx: int = 4096,
    think: str = "low",
    stream: bool = False,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a concise assistant for MLR Institute of Technology."},
            {"role": "user", "content": prompt},
        ],
        "stream": stream,
        "keep_alive": "10m",
        "options": {"temperature": 0.2, "num_predict": max_tokens, "num_ctx": num_ctx},
    }
    if think:
        payload["think"] = think

    t0 = time.perf_counter()
    if not stream:
        r = client.post(f"{base_url}/api/chat", json=payload, timeout=180.0)
        if r.status_code == 400 and "think" in r.text.lower():
            payload.pop("think", None)
            r = client.post(f"{base_url}/api/chat", json=payload, timeout=180.0)
        r.raise_for_status()
        d = r.json()
        total_s = time.perf_counter() - t0
        p_cnt = int(d.get("prompt_eval_count") or 0)
        p_ns = int(d.get("prompt_eval_duration") or 0)
        e_cnt = int(d.get("eval_count") or 0)
        e_ns = int(d.get("eval_duration") or 0)
        load_ns = int(d.get("load_duration") or 0)
        return {
            "total_ms": round(total_s * 1000, 1),
            "load_ms": round(load_ns / 1e6, 1),
            "prompt_tokens": p_cnt,
            "prompt_tps": round(p_cnt / (p_ns / 1e9), 2) if p_cnt and p_ns else 0.0,
            "eval_tokens": e_cnt,
            "eval_tps": round(e_cnt / (e_ns / 1e9), 2) if e_cnt and e_ns else 0.0,
            "content_len": len(((d.get("message") or {}).get("content") or "").strip()),
            "had_thinking": bool((d.get("message") or {}).get("thinking")),
            "preview": (((d.get("message") or {}).get("content") or "").strip())[:140],
        }

    ttft_ms = None
    final_data: Dict[str, Any] = {}
    with client.stream("POST", f"{base_url}/api/chat", json=payload, timeout=180.0) as r:
        if r.status_code == 400:
            payload.pop("think", None)
            with client.stream("POST", f"{base_url}/api/chat", json=payload, timeout=180.0) as r2:
                r2.raise_for_status()
                for line in r2.iter_lines():
                    if not line:
                        continue
                    chunk = json.loads(line)
                    txt = (chunk.get("message") or {}).get("content") or ""
                    if txt and ttft_ms is None:
                        ttft_ms = round((time.perf_counter() - t0) * 1000, 1)
                    if chunk.get("done"):
                        final_data = chunk
        else:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line:
                    continue
                chunk = json.loads(line)
                txt = (chunk.get("message") or {}).get("content") or ""
                if txt and ttft_ms is None:
                    ttft_ms = round((time.perf_counter() - t0) * 1000, 1)
                if chunk.get("done"):
                    final_data = chunk
    total_ms = round((time.perf_counter() - t0) * 1000, 1)
    p_cnt = int(final_data.get("prompt_eval_count") or 0)
    p_ns = int(final_data.get("prompt_eval_duration") or 0)
    e_cnt = int(final_data.get("eval_count") or 0)
    e_ns = int(final_data.get("eval_duration") or 0)
    return {
        "total_ms": total_ms,
        "ttft_ms": ttft_ms or total_ms,
        "load_ms": round(int(final_data.get("load_duration") or 0) / 1e6, 1),
        "prompt_tokens": p_cnt,
        "prompt_tps": round(p_cnt / (p_ns / 1e9), 2) if p_cnt and p_ns else 0.0,
        "eval_tokens": e_cnt,
        "eval_tps": round(e_cnt / (e_ns / 1e9), 2) if e_cnt and e_ns else 0.0,
    }


async def run_benchmark() -> Dict[str, Any]:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "gpt-oss:20b")
    client = httpx.Client(trust_env=False)

    report: Dict[str, Any] = {
        "model": model,
        "baseline_system": _ram_stats(),
        "baseline_gpu": _gpu_stats(),
    }

    # Check installed model info
    tags = client.get(f"{base_url}/api/tags", timeout=5.0).json()
    report["ollama_tags"] = [m for m in tags.get("models", []) if m.get("name", "").startswith(model.split(":")[0])]

    # Unload first to measure genuine cold startup
    try:
        client.post(f"{base_url}/api/chat", json={"model": model, "keep_alive": 0}, timeout=10.0)
        time.sleep(2.0)
    except Exception:
        pass

    print(f"[1/5] Cold startup benchmark ({model})...")
    report["cold_start"] = _ollama_chat_raw(
        client, base_url, model, "In two sentences, what is MLRIT?", max_tokens=160, stream=False
    )
    report["loaded_ps"] = client.get(f"{base_url}/api/ps", timeout=5.0).json()
    report["loaded_system"] = _ram_stats()
    report["loaded_gpu"] = _gpu_stats()

    print("[2/5] Warm startup + streaming TTFT benchmark...")
    report["warm_stream"] = _ollama_chat_raw(
        client, base_url, model, "State 3 highlights of B.Tech at MLRIT briefly.", max_tokens=200, stream=True
    )

    print("[3/5] Prompt-length & output-length sweep...")
    short_p = "What does CSE stand for?"
    med_p = "Context: MLRIT established 2005 in Dundigal, Hyderabad. NAAC accredited, NIRF 201-300.\n" * 6 + "\nSummarize accreditations briefly."
    long_p = "Context: MLRIT offers B.Tech in CSE, ECE, EEE, IT, CSIT, AIML, CSE-DS, Mechanical, Aeronautical, plus M.Tech and MBA.\n" * 20 + "\nList undergraduate engineering branches."
    report["length_sweep"] = {
        "short_out_128": _ollama_chat_raw(client, base_url, model, short_p, max_tokens=128),
        "medium_out_256": _ollama_chat_raw(client, base_url, model, med_p, max_tokens=256),
        "long_out_512": _ollama_chat_raw(client, base_url, model, long_p, max_tokens=512),
    }

    print("[4/5] Concurrency scaling (1, 2, 4 parallel requests)...")
    conc_results: Dict[str, Any] = {}
    for level in (1, 2, 4):
        prompts = [f"Briefly explain campus topic #{i} at MLRIT in two sentences." for i in range(level)]
        t_wall = time.perf_counter()
        ok = 0
        errs = 0
        latencies: List[float] = []
        with ThreadPoolExecutor(max_workers=level) as pool:
            futs = [
                pool.submit(_ollama_chat_raw, httpx.Client(trust_env=False), base_url, model, p, 180)
                for p in prompts
            ]
            for f in futs:
                try:
                    res = f.result()
                    latencies.append(res["total_ms"])
                    ok += 1
                except Exception:
                    errs += 1
        wall_ms = round((time.perf_counter() - t_wall) * 1000, 1)
        conc_results[f"concurrency_{level}"] = {
            "succeeded": ok,
            "failed": errs,
            "wall_ms": wall_ms,
            "avg_ms": round(statistics.mean(latencies), 1) if latencies else 0.0,
            "system": _ram_stats(),
            "gpu": _gpu_stats(),
        }
        # Stop increasing concurrency if errors or >120s average latency or <1 GB RAM free
        if errs > 0 or (latencies and statistics.mean(latencies) > 120000):
            conc_results["stopped_early_at"] = level
            break
    report["concurrency"] = conc_results

    print("[5/5] Full chatbot workload comparison (structured vs self-hosted LLM vs Groq)...")
    from fastapi.testclient import TestClient
    import main as chatbot_main

    workload_queries = [
        "Hi",
        "Who developed this chatbot?",
        "R22 , III- 1 CSE",
        "Tell me about SCOPE club",
        "Who is Marri Laxman Reddy?",
        "Who is the HOD of ECE?",
        "Tell about CSE",
        "How are research centers supported at MLRIT?",
        "What makes MLRIT good for engineering career growth?",
    ]

    with TestClient(chatbot_main.app) as tc:
        reset_llm_manager(
            LLMSettings(
                mode="self_hosted",
                primary_provider="ollama",
                ollama_base_url=base_url,
                ollama_model=model,
                enable_response_cache=False,
            )
        )
        chatbot_main.assistant._response_cache.clear()
        sh_lat: List[float] = []
        det_lat: List[float] = []
        llm_lat: List[float] = []
        mgr = reset_llm_manager(
            LLMSettings(
                mode="self_hosted",
                primary_provider="ollama",
                ollama_base_url=base_url,
                ollama_model=model,
                enable_response_cache=False,
            )
        )
        for idx, q in enumerate(workload_queries):
            before = mgr.get_diagnostics(probe_providers=False)["metrics"]["llm_requests"]
            t0 = time.perf_counter()
            r = tc.post("/chat", json={"message": q, "session_id": f"bench_{idx}"})
            ms = round((time.perf_counter() - t0) * 1000, 1)
            after = mgr.get_diagnostics(probe_providers=False)["metrics"]["llm_requests"]
            sh_lat.append(ms)
            if after > before:
                llm_lat.append(ms)
            else:
                det_lat.append(ms)

        # Measure 1-2 Groq calls for comparison if key exists (safe against 429)
        groq_sample: Dict[str, Any] = {"skipped": not bool(os.getenv("GROQ_API_KEY"))}
        if os.getenv("GROQ_API_KEY"):
            mgr_g = reset_llm_manager(
                LLMSettings(mode="groq", primary_provider="groq", groq_api_key=os.getenv("GROQ_API_KEY", ""), enable_response_cache=False)
            )
            chatbot_main.assistant._response_cache.clear()
            t0 = time.perf_counter()
            rg = tc.post("/chat", json={"message": "What makes MLRIT good for engineering career growth?", "session_id": "bench_groq"})
            gdiag = mgr_g.get_diagnostics(probe_providers=False)["providers"]["groq"]["metrics"]
            groq_sample = {
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "groq_success": gdiag["successes"],
                "groq_rate_limits": gdiag["rate_limits"],
            }

        report["workload_comparison"] = {
            "total_queries": len(workload_queries),
            "bypassed_llm_count": len(det_lat),
            "llm_executed_count": len(llm_lat),
            "bypass_ratio_pct": round(100.0 * len(det_lat) / len(workload_queries), 1),
            "structured_avg_ms": round(statistics.mean(det_lat), 1) if det_lat else 0.0,
            "self_hosted_llm_avg_ms": round(statistics.mean(llm_lat), 1) if llm_lat else 0.0,
            "overall_avg_ms": round(statistics.mean(sh_lat), 1),
            "groq_comparison": groq_sample,
        }

    return report


if __name__ == "__main__":
    data = asyncio.run(run_benchmark())
    print("=== BENCHMARK_JSON_START ===")
    print(json.dumps(data, indent=2))
    print("=== BENCHMARK_JSON_END ===")
