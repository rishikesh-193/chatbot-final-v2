"""
Provider-Independent LLM Abstraction, Routing, Failover, Concurrency Control & Diagnostics.

Supports three operating modes:
  - groq        : Existing Groq-only behavior (default when legacy GROQ_API_KEY env is used).
  - self_hosted : Fully offline / local inference via Ollama or vLLM; NEVER contacts Groq
                  and does not require GROQ_API_KEY.
  - hybrid      : Primary -> Secondary automatic failover (in either direction:
                  groq -> ollama/vllm OR ollama/vllm -> groq) with circuit-breaker protection,
                  bounded concurrency queues, and final grounded deterministic fallback.
"""
from __future__ import annotations

import logging
import os
import queue
import re
import threading
import time
import contextvars
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

import httpx
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage

import config
from groq_metrics import (
    GroqCooldownError,
    build_http_client as build_groq_http_client,
    _parse_retry_after,
    _trip_cooldown as _trip_groq_cooldown,
)

logger = logging.getLogger("llm_provider")
class _RequestFlag:
    __slots__ = ("used_llm",)

    def __init__(self):
        self.used_llm = False


_REQUEST_TRACKER: "contextvars.ContextVar[Optional[_RequestFlag]]" = contextvars.ContextVar("_REQUEST_TRACKER", default=None)


def reset_request_llm_flag() -> contextvars.Token:
    return _REQUEST_TRACKER.set(_RequestFlag())


def did_request_use_llm() -> bool:
    tracker = _REQUEST_TRACKER.get()
    return bool(tracker and tracker.used_llm)


def restore_request_llm_flag(token: contextvars.Token) -> None:
    try:
        _REQUEST_TRACKER.reset(token)
    except Exception:
        pass


# ─── Reasoning-Trace & Harmony-Format Sanitization ────────────────────────────

_THINK_BLOCK_RE = re.compile(r"<think\b[^>]*>.*?</think>", re.IGNORECASE | re.DOTALL)
_UNCLOSED_THINK_RE = re.compile(r"<think\b[^>]*>.*$", re.IGNORECASE | re.DOTALL)
_BRACKET_THINK_RE = re.compile(r"\[THINK\].*?\[/THINK\]", re.IGNORECASE | re.DOTALL)
_HARMONY_FINAL_RE = re.compile(
    r"<\|channel\|>final(?:<\|constrain\|>[^<]+)?<\|message\|>(.*?)(?:<\|return\|>|<\|end\|>|<\|call\|>|$)",
    re.DOTALL,
)
_HARMONY_TAG_RE = re.compile(r"<\|(?:start|end|channel|message|constrain|return|call)\|>(?:analysis|commentary|final|assistant|user|system)?")


def strip_reasoning_traces(text: str) -> Tuple[str, bool]:
    """
    Ensure chain-of-thought / Harmony reasoning traces never reach chatbot users.
    Returns (cleaned_text, had_reasoning).
    """
    if not text:
        return "", False

    had_reasoning = False
    cleaned = text

    if "<|channel|>" in cleaned or "<|message|>" in cleaned:
        had_reasoning = True
        finals = _HARMONY_FINAL_RE.findall(cleaned)
        if finals:
            cleaned = "\n".join(part.strip() for part in finals if part.strip())
        else:
            # No final channel block: strip raw harmony blocks if analysis-only leaked
            if "<|channel|>analysis" in cleaned:
                before_analysis = cleaned.split("<|channel|>analysis", 1)[0]
                cleaned = before_analysis
            cleaned = _HARMONY_TAG_RE.sub("", cleaned)

    if "<think" in cleaned.lower():
        had_reasoning = True
        cleaned = _THINK_BLOCK_RE.sub("", cleaned)
        cleaned = _UNCLOSED_THINK_RE.sub("", cleaned)

    if "[THINK]" in cleaned or "[/THINK]" in cleaned:
        had_reasoning = True
        cleaned = _BRACKET_THINK_RE.sub("", cleaned)

    return cleaned.strip(), had_reasoning


class StreamingThinkFilter:
    """
    Stateful streaming filter that withholds <think>...</think> or Harmony analysis
    sections even when opening/closing tags span chunk boundaries.
    """

    def __init__(self):
        self._buf = ""
        self._in_think = False

    def feed(self, chunk: str) -> str:
        if not chunk:
            return ""
        self._buf += chunk
        out: List[str] = []

        while self._buf:
            if self._in_think:
                end_idx = self._buf.lower().find("</think>")
                if end_idx != -1:
                    self._buf = self._buf[end_idx + len("</think>") :]
                    self._in_think = False
                    continue
                # Hold up to trailing potential tag prefix
                keep = min(len(self._buf), 8)
                self._buf = self._buf[-keep:]
                break
            else:
                low = self._buf.lower()
                start_idx = low.find("<think>")
                if start_idx != -1:
                    if start_idx > 0:
                        out.append(self._buf[:start_idx])
                    self._buf = self._buf[start_idx + len("<think>") :]
                    self._in_think = True
                    continue
                # Check if buffer ends with partial "<think>"
                partial = 0
                for k in range(min(6, len(low)), 0, -1):
                    if "<think>".startswith(low[-k:]):
                        partial = k
                        break
                emit_len = len(self._buf) - partial
                if emit_len > 0:
                    out.append(self._buf[:emit_len])
                    self._buf = self._buf[emit_len:]
                break

        return "".join(out)

    def flush(self) -> str:
        if self._in_think:
            self._buf = ""
            return ""
        rem = self._buf
        self._buf = ""
        return rem


# ─── Normalized Request / Response / Errors ───────────────────────────────────

@dataclass
class LLMSettings:
    mode: str = config.LLM_MODE
    primary_provider: str = config.LLM_PRIMARY_PROVIDER
    secondary_provider: str = config.LLM_SECONDARY_PROVIDER
    enable_failover: bool = config.LLM_ENABLE_FAILOVER
    enable_response_cache: bool = config.LLM_ENABLE_RESPONSE_CACHE
    enable_metrics: bool = config.LLM_ENABLE_METRICS

    groq_api_key: str = config.GROQ_API_KEY
    groq_model: str = config.GROQ_MODEL
    groq_timeout_seconds: float = config.GROQ_REQUEST_TIMEOUT_SECONDS
    groq_max_concurrency: int = config.GROQ_MAX_CONCURRENCY

    ollama_base_url: str = config.OLLAMA_BASE_URL
    ollama_model: str = config.OLLAMA_MODEL
    ollama_num_ctx: int = config.OLLAMA_NUM_CTX
    ollama_num_gpu: Optional[int] = (
        int(config.OLLAMA_NUM_GPU) if str(config.OLLAMA_NUM_GPU).strip().lstrip("-").isdigit() else None
    )
    ollama_keep_alive: str = config.OLLAMA_KEEP_ALIVE
    ollama_think_level: str = config.OLLAMA_THINK_LEVEL

    vllm_base_url: str = config.VLLM_BASE_URL
    vllm_model: str = config.VLLM_MODEL
    vllm_api_key: str = config.VLLM_API_KEY

    max_output_tokens: int = config.LLM_MAX_OUTPUT_TOKENS
    max_context_chars: int = config.LLM_MAX_CONTEXT_CHARS
    temperature: float = config.LLM_TEMPERATURE
    request_timeout_seconds: float = config.LLM_REQUEST_TIMEOUT_SECONDS
    max_concurrent_requests: int = config.LLM_MAX_CONCURRENT_REQUESTS
    max_queue_size: int = config.LLM_MAX_QUEUE_SIZE
    queue_timeout_seconds: float = config.LLM_QUEUE_TIMEOUT_SECONDS
    circuit_failure_threshold: int = config.LLM_CIRCUIT_FAILURE_THRESHOLD
    circuit_cooldown_seconds: float = config.LLM_CIRCUIT_COOLDOWN_SECONDS


@dataclass
class LLMResponse:
    content: str
    provider: str
    model: str
    latency_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    tokens_per_sec: float = 0.0
    reasoning_stripped: bool = False
    raw_metadata: Dict[str, Any] = field(default_factory=dict)


class ProviderError(RuntimeError):
    """Normalized provider failure used for failover & circuit-breaker decisions."""

    def __init__(
        self,
        provider: str,
        reason: str,
        message: str,
        *,
        status_code: Optional[int] = None,
        retry_after: Optional[float] = None,
        retryable: bool = True,
    ):
        super().__init__(message)
        self.provider = provider
        self.reason = reason
        self.status_code = status_code
        self.retry_after = retry_after
        self.retryable = retryable


class AllProvidersFailedError(RuntimeError):
    """Raised when every permitted provider (primary and secondary) failed."""

    def __init__(self, errors: Sequence[ProviderError]):
        self.errors = list(errors)
        summary = "; ".join(f"{e.provider}({e.reason})" for e in self.errors) or "no configured provider"
        super().__init__(f"All configured LLM providers failed: {summary}")


def _normalize_messages(messages: Any) -> List[Dict[str, str]]:
    """Convert LangChain BaseMessage lists or OpenAI dict lists into canonical role/content dicts."""
    normalized: List[Dict[str, str]] = []
    if isinstance(messages, str):
        return [{"role": "user", "content": messages}]

    for msg in messages or []:
        if isinstance(msg, dict):
            role = str(msg.get("role", "user")).lower()
            if role not in ("system", "user", "assistant"):
                role = "user"
            normalized.append({"role": role, "content": str(msg.get("content", ""))})
        elif isinstance(msg, BaseMessage):
            mtype = getattr(msg, "type", "human")
            role = "system" if mtype == "system" else ("assistant" if mtype == "ai" else "user")
            normalized.append({"role": role, "content": str(getattr(msg, "content", "") or "")})
        else:
            normalized.append({"role": "user", "content": str(msg)})
    return normalized


def _classify_exception(provider: str, exc: Exception) -> ProviderError:
    if isinstance(exc, ProviderError):
        return exc

    msg = str(exc) or exc.__class__.__name__
    low = msg.lower()
    status_code = getattr(exc, "status_code", None)
    if status_code is None and hasattr(exc, "response") and getattr(exc, "response", None) is not None:
        status_code = getattr(exc.response, "status_code", None)

    retry_after = None
    resp_obj = getattr(exc, "response", None)
    if resp_obj is not None and hasattr(resp_obj, "headers"):
        try:
            retry_after = _parse_retry_after(resp_obj.headers)
        except Exception:
            pass

    if isinstance(exc, GroqCooldownError) or status_code == 429 or "429" in msg or "rate_limit" in low or "resource_exhausted" in low or "too many requests" in low:
        is_daily = any(k in low for k in ("requests per day", "rpd", "daily", "quota"))
        return ProviderError(
            provider,
            "quota_exhausted" if is_daily else "rate_limit",
            msg,
            status_code=429,
            retry_after=retry_after or (120.0 if is_daily else 20.0),
            retryable=True,
        )
    if status_code in (401, 403) or "invalid_api_key" in low or "unauthorized" in low or "authentication" in low or "api_key" in low and "missing" in low:
        return ProviderError(provider, "auth_error", msg, status_code=status_code or 401, retryable=True)
    if status_code == 404 or "model_not_found" in low or "model_decommissioned" in low or "does not exist" in low or "not found" in low and "model" in low or "pull" in low:
        return ProviderError(provider, "model_not_found", msg, status_code=404, retry_after=120.0, retryable=True)
    if isinstance(exc, (httpx.TimeoutException, TimeoutError)) or "timed out" in low or "timeout" in low:
        return ProviderError(provider, "timeout", msg, status_code=504, retryable=True)
    if isinstance(exc, (httpx.ConnectError, httpx.NetworkError, ConnectionError)) or "connection" in low or "refused" in low or "unreachable" in low:
        return ProviderError(provider, "connection_error", msg, status_code=503, retryable=True)
    if status_code is not None and status_code >= 500:
        return ProviderError(provider, "server_error", msg, status_code=status_code, retryable=True)
    return ProviderError(provider, "provider_error", msg, status_code=status_code, retryable=True)


# ─── Provider Implementations ─────────────────────────────────────────────────

class BaseLLMProvider:
    name: str = "base"

    def __init__(self, model: str):
        self.model = model

    def is_configured(self) -> Tuple[bool, str]:
        return True, "ok"

    def health_check(self, timeout: float = 2.0) -> Dict[str, Any]:
        return {"provider": self.name, "model": self.model, "available": False}

    def invoke(
        self,
        messages: Any,
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> LLMResponse:
        raise NotImplementedError

    def stream(
        self,
        messages: Any,
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> Iterator[str]:
        resp = self.invoke(messages, temperature=temperature, max_tokens=max_tokens, timeout=timeout)
        if resp.content:
            yield resp.content

    def close(self) -> None:
        pass


class GroqProvider(BaseLLMProvider):
    name = "groq"

    def __init__(self, api_key: str, model: str, timeout: float = 12.0):
        super().__init__(model=model)
        self.api_key = (api_key or "").strip()
        self.default_timeout = timeout
        self._lock = threading.Lock()
        self._client = None
        self._client_key: Optional[Tuple[str, str, float]] = None

    def is_configured(self) -> Tuple[bool, str]:
        if not self.api_key or self.api_key.startswith("your_") or self.api_key.startswith("replace_with_"):
            return False, "GROQ_API_KEY not configured"
        return True, "ok"

    def _get_client(self, temperature: float, max_tokens: int, timeout: float):
        ok, reason = self.is_configured()
        if not ok:
            raise ProviderError(self.name, "auth_error", reason, status_code=401)
        from langchain_groq import ChatGroq

        eff_timeout = min(timeout, self.default_timeout) if self.default_timeout else timeout
        key = (self.api_key, self.model, round(eff_timeout, 2))
        with self._lock:
            if self._client is None or self._client_key != key:
                self._client = ChatGroq(
                    model=self.model,
                    groq_api_key=self.api_key,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    max_retries=0,
                    request_timeout=eff_timeout,
                    http_client=build_groq_http_client(),
                )
                self._client_key = key
            return self._client

    def health_check(self, timeout: float = 2.0) -> Dict[str, Any]:
        ok, reason = self.is_configured()
        return {
            "provider": self.name,
            "model": self.model,
            "configured": ok,
            "available": ok,
            "detail": reason if not ok else "configured (external API)",
        }

    def invoke(
        self,
        messages: Any,
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        try:
            client = self._get_client(temperature, max_tokens, timeout)
            lc_messages = _to_langchain_messages(messages)
            raw_resp = client.invoke(lc_messages)
            raw_text = (getattr(raw_resp, "content", "") or "").strip()
            cleaned, had_reasoning = strip_reasoning_traces(raw_text)
            if not cleaned:
                raise ProviderError(self.name, "empty_response", "Groq returned empty response", retryable=True)
            usage = ((getattr(raw_resp, "response_metadata", None) or {}).get("token_usage") or {})
            prompt_t = int(usage.get("prompt_tokens") or 0)
            comp_t = int(usage.get("completion_tokens") or 0)
            total_t = int(usage.get("total_tokens") or (prompt_t + comp_t))
            latency_ms = 1000.0 * (time.perf_counter() - t0)
            tok_s = (comp_t / (latency_ms / 1000.0)) if comp_t > 0 and latency_ms > 0 else 0.0
            return LLMResponse(
                content=cleaned,
                provider=self.name,
                model=self.model,
                latency_ms=latency_ms,
                prompt_tokens=prompt_t,
                completion_tokens=comp_t,
                total_tokens=total_t,
                tokens_per_sec=tok_s,
                reasoning_stripped=had_reasoning,
                raw_metadata={"token_usage": usage},
            )
        except Exception as exc:
            pe = _classify_exception(self.name, exc)
            if pe.reason in ("rate_limit", "quota_exhausted") and pe.retry_after:
                _trip_groq_cooldown(pe.retry_after)
            raise pe from exc

    def stream(
        self,
        messages: Any,
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> Iterator[str]:
        try:
            client = self._get_client(temperature, max_tokens, timeout)
            lc_messages = _to_langchain_messages(messages)
            filt = StreamingThinkFilter()
            emitted = False
            for chunk in client.stream(lc_messages):
                piece = getattr(chunk, "content", "") or ""
                if piece:
                    clean_piece = filt.feed(piece)
                    if clean_piece:
                        emitted = True
                        yield clean_piece
            tail = filt.flush()
            if tail:
                emitted = True
                yield tail
            if not emitted:
                raise ProviderError(self.name, "empty_response", "Groq stream yielded no visible content", retryable=True)
        except Exception as exc:
            pe = _classify_exception(self.name, exc)
            if pe.reason in ("rate_limit", "quota_exhausted") and pe.retry_after:
                _trip_groq_cooldown(pe.retry_after)
            raise pe from exc


class OllamaProvider(BaseLLMProvider):
    name = "ollama"

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        num_ctx: int = 4096,
        num_gpu: Optional[int] = None,
        keep_alive: str = "5m",
        think_level: str = "low",
    ):
        super().__init__(model=model)
        self.base_url = (base_url or "http://127.0.0.1:11434").rstrip("/")
        self.num_ctx = num_ctx
        self.num_gpu = num_gpu
        self.keep_alive = keep_alive
        self.think_level = (think_level or "low").strip().lower()
        self._supports_think: Optional[bool] = None
        self._http = httpx.Client(trust_env=False)

    def is_configured(self) -> Tuple[bool, str]:
        if not self.base_url.lower().startswith(("http://", "https://")):
            return False, f"Invalid OLLAMA_BASE_URL: {self.base_url}"
        if not self.model:
            return False, "OLLAMA_MODEL is empty"
        return True, "ok"

    def health_check(self, timeout: float = 2.0) -> Dict[str, Any]:
        info: Dict[str, Any] = {
            "provider": self.name,
            "model": self.model,
            "configured": True,
            "available": False,
            "model_installed": False,
            "model_loaded": False,
            "size_bytes": 0,
            "size_vram_bytes": 0,
            "processor": "",
        }
        ok, reason = self.is_configured()
        if not ok:
            info["configured"] = False
            info["detail"] = reason
            return info

        try:
            r_tags = self._http.get(f"{self.base_url}/api/tags", timeout=timeout)
            if r_tags.status_code != 200:
                info["detail"] = f"HTTP {r_tags.status_code} from /api/tags"
                return info
            models = r_tags.json().get("models") or []
            target_low = self.model.lower()
            matched = None
            for m in models:
                m_name = str(m.get("name", "")).lower()
                if m_name == target_low or m_name.split(":")[0] == target_low:
                    matched = m
                    break
            info["available"] = True
            if matched:
                info["model_installed"] = True
                info["size_bytes"] = int(matched.get("size") or 0)
                info["digest"] = matched.get("digest", "")[:16]
                info["details"] = matched.get("details") or {}
            else:
                info["detail"] = f"Model '{self.model}' not pulled in Ollama"

            try:
                r_ps = self._http.get(f"{self.base_url}/api/ps", timeout=timeout)
                if r_ps.status_code == 200:
                    for pm in r_ps.json().get("models") or []:
                        p_name = str(pm.get("name", "")).lower()
                        if p_name == target_low or p_name.split(":")[0] == target_low:
                            info["model_loaded"] = True
                            info["size_vram_bytes"] = int(pm.get("size_vram") or 0)
                            info["size_bytes"] = int(pm.get("size") or info["size_bytes"])
                            size_tot = int(pm.get("size") or 0)
                            vram = int(pm.get("size_vram") or 0)
                            if size_tot > 0:
                                gpu_pct = round(100.0 * vram / size_tot)
                                info["processor"] = f"{gpu_pct}% GPU / {100 - gpu_pct}% CPU"
                            break
            except Exception:
                pass
            return info
        except Exception as exc:
            info["detail"] = str(exc)
            return info

    def _build_payload(
        self,
        messages: Any,
        *,
        temperature: float,
        max_tokens: int,
        stream: bool,
        include_think: bool,
    ) -> Dict[str, Any]:
        options: Dict[str, Any] = {
            "temperature": temperature,
            "num_predict": max_tokens,
            "num_ctx": self.num_ctx,
        }
        if self.num_gpu is not None:
            options["num_gpu"] = self.num_gpu

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": _normalize_messages(messages),
            "stream": stream,
            "keep_alive": self.keep_alive,
            "options": options,
        }
        if include_think and self._supports_think is not False and self.think_level not in ("", "auto", "default"):
            if self.think_level in ("low", "medium", "high"):
                payload["think"] = self.think_level
            elif self.think_level in ("false", "0", "off", "no"):
                payload["think"] = False
            elif self.think_level in ("true", "1", "on", "yes"):
                payload["think"] = True
        return payload

    def invoke(
        self,
        messages: Any,
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        use_think = self._supports_think is not False
        for attempt in range(2):
            payload = self._build_payload(
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=False,
                include_think=use_think,
            )
            try:
                resp = self._http.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                    timeout=httpx.Timeout(timeout, connect=min(5.0, timeout)),
                )
            except Exception as exc:
                raise _classify_exception(self.name, exc) from exc

            if resp.status_code == 400 and use_think and "think" in resp.text.lower() and attempt == 0:
                self._supports_think = False
                use_think = False
                continue

            if resp.status_code == 404:
                raise ProviderError(
                    self.name,
                    "model_not_found",
                    f"Ollama model '{self.model}' not found ({resp.text[:200]})",
                    status_code=404,
                    retry_after=60.0,
                )
            if resp.status_code == 429:
                raise ProviderError(self.name, "rate_limit", f"Ollama HTTP 429: {resp.text[:200]}", status_code=429)
            if resp.status_code >= 500:
                raise ProviderError(self.name, "server_error", f"Ollama HTTP {resp.status_code}: {resp.text[:200]}", status_code=resp.status_code)
            if resp.status_code != 200:
                raise ProviderError(self.name, "provider_error", f"Ollama HTTP {resp.status_code}: {resp.text[:200]}", status_code=resp.status_code)

            if use_think and self._supports_think is None:
                self._supports_think = True

            data = resp.json()
            msg_obj = data.get("message") or {}
            raw_content = str(msg_obj.get("content") or "")
            had_thinking_field = bool(msg_obj.get("thinking"))
            cleaned, had_inline_reasoning = strip_reasoning_traces(raw_content)
            if not cleaned:
                raise ProviderError(
                    self.name,
                    "empty_response",
                    "Ollama returned empty assistant content (reasoning exhausted output budget)"
                    if had_thinking_field
                    else "Ollama returned empty response",
                    retryable=True,
                )

            prompt_t = int(data.get("prompt_eval_count") or 0)
            comp_t = int(data.get("eval_count") or 0)
            eval_ns = int(data.get("eval_duration") or 0)
            latency_ms = 1000.0 * (time.perf_counter() - t0)
            tok_s = (comp_t / (eval_ns / 1e9)) if comp_t > 0 and eval_ns > 0 else (
                (comp_t / (latency_ms / 1000.0)) if comp_t > 0 and latency_ms > 0 else 0.0
            )

            return LLMResponse(
                content=cleaned,
                provider=self.name,
                model=self.model,
                latency_ms=latency_ms,
                prompt_tokens=prompt_t,
                completion_tokens=comp_t,
                total_tokens=prompt_t + comp_t,
                tokens_per_sec=tok_s,
                reasoning_stripped=had_thinking_field or had_inline_reasoning,
                raw_metadata={
                    "token_usage": {
                        "prompt_tokens": prompt_t,
                        "completion_tokens": comp_t,
                        "total_tokens": prompt_t + comp_t,
                    },
                    "eval_duration_ns": eval_ns,
                    "load_duration_ns": int(data.get("load_duration") or 0),
                    "total_duration_ns": int(data.get("total_duration") or 0),
                },
            )

        raise ProviderError(self.name, "provider_error", "Ollama request exhausted retries")

    def stream(
        self,
        messages: Any,
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> Iterator[str]:
        import json as _json

        payload = self._build_payload(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
            include_think=(self._supports_think is not False),
        )
        filt = StreamingThinkFilter()
        emitted = False
        try:
            with self._http.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=httpx.Timeout(timeout, connect=min(5.0, timeout)),
            ) as resp:
                if resp.status_code == 400 and "think" in resp.read().decode("utf-8", errors="ignore").lower():
                    self._supports_think = False
                    payload = self._build_payload(
                        messages, temperature=temperature, max_tokens=max_tokens, stream=True, include_think=False
                    )
                    yield from self._stream_once(payload, timeout, filt)
                    return
                if resp.status_code == 404:
                    raise ProviderError(self.name, "model_not_found", f"Ollama model '{self.model}' not found", status_code=404)
                if resp.status_code == 429:
                    raise ProviderError(self.name, "rate_limit", "Ollama HTTP 429", status_code=429)
                if resp.status_code >= 500:
                    raise ProviderError(self.name, "server_error", f"Ollama HTTP {resp.status_code}", status_code=resp.status_code)
                if resp.status_code != 200:
                    raise ProviderError(self.name, "provider_error", f"Ollama HTTP {resp.status_code}", status_code=resp.status_code)

                for line in resp.iter_lines():
                    if not line:
                        continue
                    try:
                        chunk = _json.loads(line)
                    except Exception:
                        continue
                    piece = str((chunk.get("message") or {}).get("content") or "")
                    if piece:
                        clean_piece = filt.feed(piece)
                        if clean_piece:
                            emitted = True
                            yield clean_piece
            tail = filt.flush()
            if tail:
                emitted = True
                yield tail
            if not emitted:
                raise ProviderError(self.name, "empty_response", "Ollama stream yielded no visible content", retryable=True)
        except Exception as exc:
            raise _classify_exception(self.name, exc) from exc

    def _stream_once(self, payload: Dict[str, Any], timeout: float, filt: StreamingThinkFilter) -> Iterator[str]:
        import json as _json

        emitted = False
        with self._http.stream(
            "POST",
            f"{self.base_url}/api/chat",
            json=payload,
            timeout=httpx.Timeout(timeout, connect=min(5.0, timeout)),
        ) as resp:
            if resp.status_code != 200:
                raise ProviderError(self.name, "provider_error", f"Ollama HTTP {resp.status_code}", status_code=resp.status_code)
            for line in resp.iter_lines():
                if not line:
                    continue
                try:
                    chunk = _json.loads(line)
                except Exception:
                    continue
                piece = str((chunk.get("message") or {}).get("content") or "")
                if piece:
                    clean_piece = filt.feed(piece)
                    if clean_piece:
                        emitted = True
                        yield clean_piece
        tail = filt.flush()
        if tail:
            emitted = True
            yield tail
        if not emitted:
            raise ProviderError(self.name, "empty_response", "Ollama stream yielded no visible content", retryable=True)

    def close(self) -> None:
        try:
            self._http.close()
        except Exception:
            pass


class VLLMProvider(BaseLLMProvider):
    """OpenAI-compatible vLLM (or remote OpenAI-compatible GPU inference) provider."""

    name = "vllm"

    def __init__(self, base_url: str, model: str, api_key: str = ""):
        super().__init__(model=model)
        self.base_url = (base_url or "http://127.0.0.1:8002/v1").rstrip("/")
        self.api_key = (api_key or "").strip()
        self._http = httpx.Client(trust_env=False)

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def is_configured(self) -> Tuple[bool, str]:
        if not self.base_url.lower().startswith(("http://", "https://")):
            return False, f"Invalid VLLM_BASE_URL: {self.base_url}"
        if not self.model:
            return False, "VLLM_MODEL is empty"
        return True, "ok"

    def health_check(self, timeout: float = 2.0) -> Dict[str, Any]:
        info: Dict[str, Any] = {
            "provider": self.name,
            "model": self.model,
            "configured": True,
            "available": False,
            "model_installed": False,
        }
        ok, reason = self.is_configured()
        if not ok:
            info["configured"] = False
            info["detail"] = reason
            return info
        try:
            resp = self._http.get(f"{self.base_url}/models", headers=self._headers(), timeout=timeout)
            if resp.status_code != 200:
                info["detail"] = f"HTTP {resp.status_code} from /models"
                return info
            ids = [str(m.get("id", "")) for m in (resp.json().get("data") or [])]
            info["available"] = True
            info["model_installed"] = self.model in ids or any(self.model.lower() == mid.lower() for mid in ids)
            if not info["model_installed"]:
                info["detail"] = f"Served models {ids} do not include '{self.model}'"
            return info
        except Exception as exc:
            info["detail"] = str(exc)
            return info

    def invoke(
        self,
        messages: Any,
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        payload = {
            "model": self.model,
            "messages": _normalize_messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        try:
            resp = self._http.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
                timeout=httpx.Timeout(timeout, connect=min(5.0, timeout)),
            )
        except Exception as exc:
            raise _classify_exception(self.name, exc) from exc

        if resp.status_code == 404:
            raise ProviderError(self.name, "model_not_found", f"vLLM model '{self.model}' not found", status_code=404, retry_after=60.0)
        if resp.status_code in (401, 403):
            raise ProviderError(self.name, "auth_error", f"vLLM auth failed (HTTP {resp.status_code})", status_code=resp.status_code)
        if resp.status_code == 429:
            ra = _parse_retry_after(resp.headers)
            raise ProviderError(self.name, "rate_limit", "vLLM HTTP 429", status_code=429, retry_after=ra or 15.0)
        if resp.status_code >= 500:
            raise ProviderError(self.name, "server_error", f"vLLM HTTP {resp.status_code}: {resp.text[:200]}", status_code=resp.status_code)
        if resp.status_code != 200:
            raise ProviderError(self.name, "provider_error", f"vLLM HTTP {resp.status_code}: {resp.text[:200]}", status_code=resp.status_code)

        data = resp.json()
        choices = data.get("choices") or []
        raw_content = str(((choices[0].get("message") or {}).get("content") or "")) if choices else ""
        cleaned, had_reasoning = strip_reasoning_traces(raw_content)
        if not cleaned:
            raise ProviderError(self.name, "empty_response", "vLLM returned empty response", retryable=True)

        usage = data.get("usage") or {}
        prompt_t = int(usage.get("prompt_tokens") or 0)
        comp_t = int(usage.get("completion_tokens") or 0)
        total_t = int(usage.get("total_tokens") or (prompt_t + comp_t))
        latency_ms = 1000.0 * (time.perf_counter() - t0)
        tok_s = (comp_t / (latency_ms / 1000.0)) if comp_t > 0 and latency_ms > 0 else 0.0

        return LLMResponse(
            content=cleaned,
            provider=self.name,
            model=self.model,
            latency_ms=latency_ms,
            prompt_tokens=prompt_t,
            completion_tokens=comp_t,
            total_tokens=total_t,
            tokens_per_sec=tok_s,
            reasoning_stripped=had_reasoning,
            raw_metadata={"token_usage": usage},
        )

    def stream(
        self,
        messages: Any,
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> Iterator[str]:
        import json as _json

        payload = {
            "model": self.model,
            "messages": _normalize_messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        filt = StreamingThinkFilter()
        emitted = False
        try:
            with self._http.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
                timeout=httpx.Timeout(timeout, connect=min(5.0, timeout)),
            ) as resp:
                if resp.status_code != 200:
                    raise ProviderError(
                        self.name,
                        "model_not_found" if resp.status_code == 404 else ("rate_limit" if resp.status_code == 429 else "provider_error"),
                        f"vLLM HTTP {resp.status_code}",
                        status_code=resp.status_code,
                    )
                for line in resp.iter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = _json.loads(data_str)
                    except Exception:
                        continue
                    delta = ((chunk.get("choices") or [{}])[0].get("delta") or {})
                    piece = str(delta.get("content") or "")
                    if piece:
                        clean_piece = filt.feed(piece)
                        if clean_piece:
                            emitted = True
                            yield clean_piece
            tail = filt.flush()
            if tail:
                emitted = True
                yield tail
            if not emitted:
                raise ProviderError(self.name, "empty_response", "vLLM stream yielded no visible content", retryable=True)
        except Exception as exc:
            raise _classify_exception(self.name, exc) from exc

    def close(self) -> None:
        try:
            self._http.close()
        except Exception:
            pass


def _to_langchain_messages(messages: Any) -> List[BaseMessage]:
    from langchain_core.messages import HumanMessage, SystemMessage

    if isinstance(messages, list) and all(isinstance(m, BaseMessage) for m in messages):
        return messages
    out: List[BaseMessage] = []
    for m in _normalize_messages(messages):
        if m["role"] == "system":
            out.append(SystemMessage(content=m["content"]))
        elif m["role"] == "assistant":
            out.append(AIMessage(content=m["content"]))
        else:
            out.append(HumanMessage(content=m["content"]))
    return out


# ─── Concurrency Gate & Circuit Breaker ──────────────────────────────────────

class BoundedProviderGate:
    """
    Fair FIFO concurrency limiter + bounded wait queue for an inference provider.
    Protects local GPU/RAM from overload without blocking structured fast-paths.
    """

    def __init__(self, max_concurrent: int, max_queue_size: int, queue_timeout: float):
        self.max_concurrent = max(1, max_concurrent)
        self.max_queue_size = max(1, max_queue_size)
        self.queue_timeout = max(0.5, queue_timeout)
        self._cond = threading.Condition()
        self._active = 0
        self._waiters: deque[int] = deque()
        self._next_ticket = 1

    def acquire(self, provider_name: str, cancel_event: Optional[threading.Event] = None) -> None:
        deadline = time.monotonic() + self.queue_timeout
        with self._cond:
            if self._active < self.max_concurrent and not self._waiters:
                self._active += 1
                return
            if len(self._waiters) >= self.max_queue_size:
                raise ProviderError(
                    provider_name,
                    "queue_full",
                    f"{provider_name} inference queue is full ({len(self._waiters)}/{self.max_queue_size})",
                    status_code=503,
                )
            ticket = self._next_ticket
            self._next_ticket += 1
            self._waiters.append(ticket)
            try:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        raise ProviderError(provider_name, "cancelled", f"{provider_name} request cancelled", status_code=499)
                    if self._active < self.max_concurrent and self._waiters and self._waiters[0] == ticket:
                        self._waiters.popleft()
                        self._active += 1
                        return
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise ProviderError(
                            provider_name,
                            "timeout",
                            f"{provider_name} queue wait timed out after {self.queue_timeout:.1f}s",
                            status_code=503,
                        )
                    self._cond.wait(timeout=min(remaining, 0.25))
            finally:
                if ticket in self._waiters:
                    try:
                        self._waiters.remove(ticket)
                    except ValueError:
                        pass
                    self._cond.notify_all()

    def release(self) -> None:
        with self._cond:
            if self._active > 0:
                self._active -= 1
            self._cond.notify_all()

    def stats(self) -> Dict[str, int]:
        with self._cond:
            return {
                "active_requests": self._active,
                "queue_size": len(self._waiters),
                "max_concurrent": self.max_concurrent,
                "max_queue_size": self.max_queue_size,
            }


class CircuitBreaker:
    """Per-provider circuit breaker with automatic cooldown & half-open recovery."""

    def __init__(self, failure_threshold: int = 3, default_cooldown_s: float = 30.0):
        self.failure_threshold = max(1, failure_threshold)
        self.default_cooldown_s = max(2.0, default_cooldown_s)
        self._lock = threading.Lock()
        self._consecutive_failures = 0
        self._open_until = 0.0
        self._last_reason = ""

    def is_open(self) -> Tuple[bool, float]:
        with self._lock:
            rem = self._open_until - time.monotonic()
            return (rem > 0), max(0.0, rem)

    def record_success(self) -> None:
        with self._lock:
            self._consecutive_failures = 0
            self._open_until = 0.0
            self._last_reason = ""

    def record_failure(self, err: ProviderError) -> None:
        with self._lock:
            self._last_reason = err.reason
            immediate_reasons = {"rate_limit", "quota_exhausted", "model_not_found", "auth_error"}
            if err.reason in immediate_reasons:
                cooldown = float(err.retry_after) if err.retry_after else self.default_cooldown_s
                cooldown = max(2.0, min(cooldown, 300.0))
                self._consecutive_failures += 1
                self._open_until = max(self._open_until, time.monotonic() + cooldown)
                logger.warning(f"Circuit opened for {err.provider} ({err.reason}) for {cooldown:.1f}s")
            else:
                self._consecutive_failures += 1
                if self._consecutive_failures >= self.failure_threshold:
                    self._open_until = max(self._open_until, time.monotonic() + self.default_cooldown_s)
                    logger.warning(
                        f"Circuit opened for {err.provider} after {self._consecutive_failures} failures "
                        f"({err.reason}) for {self.default_cooldown_s:.1f}s"
                    )

    def state(self) -> Dict[str, Any]:
        with self._lock:
            rem = max(0.0, self._open_until - time.monotonic())
            return {
                "state": "open" if rem > 0 else "closed",
                "cooldown_remaining_s": round(rem, 1),
                "consecutive_failures": self._consecutive_failures,
                "last_reason": self._last_reason,
            }


# ─── LLM Manager & LangChain Adapter ──────────────────────────────────────────

class LLMManager:
    """Central orchestrator handling operating modes, provider selection, failover, queueing, and metrics."""

    def __init__(self, settings: Optional[LLMSettings] = None):
        self._lock = threading.RLock()
        self.settings = settings or LLMSettings()
        self._providers: Dict[str, BaseLLMProvider] = {}
        self._gates: Dict[str, BoundedProviderGate] = {}
        self._circuits: Dict[str, CircuitBreaker] = {}
        self._metrics: Dict[str, Any] = {}
        self._shutdown_event = threading.Event()
        self._configure(self.settings)

    def reconfigure(self, settings: LLMSettings) -> None:
        with self._lock:
            self.close_providers()
            self.settings = settings
            self._shutdown_event.clear()
            self._configure(settings)

    def _configure(self, s: LLMSettings) -> None:
        self._providers = {
            "ollama": OllamaProvider(
                base_url=s.ollama_base_url,
                model=s.ollama_model,
                num_ctx=s.ollama_num_ctx,
                num_gpu=s.ollama_num_gpu,
                keep_alive=s.ollama_keep_alive,
                think_level=s.ollama_think_level,
            ),
            "vllm": VLLMProvider(
                base_url=s.vllm_base_url,
                model=s.vllm_model,
                api_key=s.vllm_api_key,
            ),
        }
        # Only register Groq provider if not in pure self_hosted mode (guarantees zero Groq dependency)
        if s.mode != "self_hosted":
            self._providers["groq"] = GroqProvider(
                api_key=s.groq_api_key,
                model=s.groq_model,
                timeout=s.groq_timeout_seconds,
            )

        self._gates = {
            "groq": BoundedProviderGate(s.groq_max_concurrency, s.max_queue_size, s.queue_timeout_seconds),
            "ollama": BoundedProviderGate(s.max_concurrent_requests, s.max_queue_size, s.queue_timeout_seconds),
            "vllm": BoundedProviderGate(s.max_concurrent_requests, s.max_queue_size, s.queue_timeout_seconds),
        }
        self._circuits = {
            name: CircuitBreaker(s.circuit_failure_threshold, s.circuit_cooldown_seconds)
            for name in ("groq", "ollama", "vllm")
        }
        self._metrics = {
            "total_requests": 0,
            "deterministic_responses": 0,
            "llm_requests": 0,
            "cache_hits": 0,
            "failovers": 0,
            "both_providers_failed": 0,
            "providers": {
                name: {
                    "requests": 0,
                    "successes": 0,
                    "errors": 0,
                    "rate_limits": 0,
                    "timeouts": 0,
                    "total_latency_ms": 0.0,
                    "total_completion_tokens": 0,
                    "total_prompt_tokens": 0,
                    "tok_s_samples": 0,
                    "tok_s_sum": 0.0,
                }
                for name in ("groq", "ollama", "vllm")
            },
        }

    def resolve_provider_chain(self) -> List[str]:
        s = self.settings
        mode = (s.mode or "groq").lower()
        primary = (s.primary_provider or ("ollama" if mode == "self_hosted" else "groq")).lower()
        secondary = (s.secondary_provider or "").lower()

        if mode == "groq":
            return ["groq"]

        if mode == "self_hosted":
            chain: List[str] = []
            if primary in ("ollama", "vllm"):
                chain.append(primary)
            else:
                chain.append("ollama")
            if s.enable_failover and secondary in ("ollama", "vllm") and secondary not in chain:
                chain.append(secondary)
            return chain

        # hybrid
        chain = [primary if primary in self._providers else "groq"]
        if s.enable_failover and secondary and secondary in self._providers and secondary not in chain:
            chain.append(secondary)
        return chain

    def active_model_signature(self) -> str:
        chain = self.resolve_provider_chain()
        parts = []
        for pname in chain:
            prov = self._providers.get(pname)
            if prov:
                parts.append(f"{pname}:{prov.model}")
        return f"{self.settings.mode}|{'->'.join(parts)}"

    def record_chat_request(self, *, deterministic: bool, cache_hit: bool = False) -> None:
        if not self.settings.enable_metrics:
            return
        with self._lock:
            self._metrics["total_requests"] += 1
            if cache_hit:
                self._metrics["cache_hits"] += 1
            if deterministic:
                self._metrics["deterministic_responses"] += 1

    def invoke(
        self,
        messages: Any,
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> LLMResponse:
        if self._shutdown_event.is_set():
            raise ProviderError("manager", "shutdown", "Backend is shutting down", retryable=False)

        s = self.settings
        temp = s.temperature if temperature is None else temperature
        toks = s.max_output_tokens if max_tokens is None else max_tokens
        tout = s.request_timeout_seconds if timeout is None else timeout

        chain = self.resolve_provider_chain()
        errors: List[ProviderError] = []

        if s.enable_metrics:
            with self._lock:
                self._metrics["llm_requests"] += 1
        tracker = _REQUEST_TRACKER.get()
        if tracker is not None:
            tracker.used_llm = True

        for idx, pname in enumerate(chain):
            prov = self._providers.get(pname)
            if prov is None:
                continue

            circuit = self._circuits[pname]
            is_open, rem = circuit.is_open()
            if is_open:
                err = ProviderError(
                    pname,
                    "circuit_open",
                    f"{pname} circuit open ({rem:.1f}s remaining)",
                    status_code=503,
                    retry_after=rem,
                )
                errors.append(err)
                if idx + 1 < len(chain):
                    self._record_failover()
                continue

            ok, cfg_reason = prov.is_configured()
            if not ok:
                err = ProviderError(pname, "auth_error", cfg_reason, status_code=401)
                errors.append(err)
                circuit.record_failure(err)
                if idx + 1 < len(chain):
                    self._record_failover()
                continue

            gate = self._gates[pname]
            acquired = False
            try:
                gate.acquire(pname, cancel_event=self._shutdown_event)
                acquired = True
                if s.enable_metrics:
                    with self._lock:
                        self._metrics["providers"][pname]["requests"] += 1

                resp = prov.invoke(messages, temperature=temp, max_tokens=toks, timeout=tout)
                circuit.record_success()
                self._record_success(pname, resp)
                return resp
            except Exception as exc:
                pe = _classify_exception(pname, exc)
                errors.append(pe)
                circuit.record_failure(pe)
                self._record_error(pname, pe)
                logger.warning(f"Provider '{pname}' failed ({pe.reason}): {pe}")
                if idx + 1 < len(chain):
                    self._record_failover()
            finally:
                if acquired:
                    gate.release()

        if s.enable_metrics:
            with self._lock:
                self._metrics["both_providers_failed"] += 1
        raise AllProvidersFailedError(errors)

    def stream(
        self,
        messages: Any,
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> Iterator[str]:
        if self._shutdown_event.is_set():
            raise ProviderError("manager", "shutdown", "Backend is shutting down", retryable=False)

        s = self.settings
        temp = s.temperature if temperature is None else temperature
        toks = s.max_output_tokens if max_tokens is None else max_tokens
        tout = s.request_timeout_seconds if timeout is None else timeout

        chain = self.resolve_provider_chain()
        errors: List[ProviderError] = []

        if s.enable_metrics:
            with self._lock:
                self._metrics["llm_requests"] += 1
        tracker = _REQUEST_TRACKER.get()
        if tracker is not None:
            tracker.used_llm = True

        for idx, pname in enumerate(chain):
            prov = self._providers.get(pname)
            if prov is None:
                continue

            circuit = self._circuits[pname]
            is_open, rem = circuit.is_open()
            if is_open:
                errors.append(ProviderError(pname, "circuit_open", f"{pname} circuit open ({rem:.1f}s remaining)", status_code=503))
                if idx + 1 < len(chain):
                    self._record_failover()
                continue

            ok, cfg_reason = prov.is_configured()
            if not ok:
                err = ProviderError(pname, "auth_error", cfg_reason, status_code=401)
                errors.append(err)
                circuit.record_failure(err)
                if idx + 1 < len(chain):
                    self._record_failover()
                continue

            gate = self._gates[pname]
            acquired = False
            emitted_any = False
            t0 = time.perf_counter()
            try:
                gate.acquire(pname, cancel_event=self._shutdown_event)
                acquired = True
                if s.enable_metrics:
                    with self._lock:
                        self._metrics["providers"][pname]["requests"] += 1

                for piece in prov.stream(messages, temperature=temp, max_tokens=toks, timeout=tout):
                    emitted_any = True
                    yield piece

                circuit.record_success()
                self._record_success(
                    pname,
                    LLMResponse(
                        content="",
                        provider=pname,
                        model=prov.model,
                        latency_ms=1000.0 * (time.perf_counter() - t0),
                    ),
                )
                return
            except Exception as exc:
                pe = _classify_exception(pname, exc)
                errors.append(pe)
                circuit.record_failure(pe)
                self._record_error(pname, pe)
                logger.warning(f"Provider '{pname}' stream failed ({pe.reason}): {pe}")
                if emitted_any:
                    # Partial response already streamed; let outer handler yield fallback tail safely
                    raise pe from exc
                if idx + 1 < len(chain):
                    self._record_failover()
            finally:
                if acquired:
                    gate.release()

        if s.enable_metrics:
            with self._lock:
                self._metrics["both_providers_failed"] += 1
        raise AllProvidersFailedError(errors)

    def _record_failover(self) -> None:
        if not self.settings.enable_metrics:
            return
        with self._lock:
            self._metrics["failovers"] += 1

    def _record_success(self, pname: str, resp: LLMResponse) -> None:
        if not self.settings.enable_metrics:
            return
        with self._lock:
            pm = self._metrics["providers"][pname]
            pm["successes"] += 1
            pm["total_latency_ms"] += resp.latency_ms
            pm["total_prompt_tokens"] += resp.prompt_tokens
            pm["total_completion_tokens"] += resp.completion_tokens
            if resp.tokens_per_sec > 0:
                pm["tok_s_samples"] += 1
                pm["tok_s_sum"] += resp.tokens_per_sec

    def _record_error(self, pname: str, pe: ProviderError) -> None:
        if not self.settings.enable_metrics:
            return
        with self._lock:
            pm = self._metrics["providers"][pname]
            pm["errors"] += 1
            if pe.reason in ("rate_limit", "quota_exhausted"):
                pm["rate_limits"] += 1
            elif pe.reason == "timeout":
                pm["timeouts"] += 1

    def get_health_summary(self, probe_local: bool = False) -> Dict[str, Any]:
        chain = self.resolve_provider_chain()
        provider_health: Dict[str, Any] = {}
        any_ready = False
        for pname in chain:
            prov = self._providers.get(pname)
            if not prov:
                continue
            if pname == "groq":
                h = prov.health_check()
            elif probe_local:
                h = prov.health_check()
            else:
                ok, reason = prov.is_configured()
                h = {"provider": pname, "model": prov.model, "configured": ok, "available": ok, "detail": reason}
            is_open, rem = self._circuits[pname].is_open()
            h["circuit_open"] = is_open
            if is_open:
                h["circuit_cooldown_remaining_s"] = round(rem, 1)
            provider_health[pname] = h
            if h.get("available") and not is_open and (pname == "groq" or not probe_local or h.get("model_installed", True)):
                any_ready = True

        return {
            "llm_mode": self.settings.mode,
            "primary_provider": chain[0] if chain else "",
            "secondary_provider": chain[1] if len(chain) > 1 else "",
            "llm_ready": any_ready,
            "providers": provider_health,
        }

    def get_diagnostics(self, probe_providers: bool = True) -> Dict[str, Any]:
        chain = self.resolve_provider_chain()
        provider_diag: Dict[str, Any] = {}
        for pname, prov in self._providers.items():
            h = (
                prov.health_check(timeout=1.0)
                if (probe_providers and pname in chain)
                else {"provider": pname, "model": prov.model, "configured": prov.is_configured()[0]}
            )
            pm = self._metrics["providers"][pname]
            succ = pm["successes"]
            avg_lat = round(pm["total_latency_ms"] / succ, 1) if succ > 0 else 0.0
            avg_tps = round(pm["tok_s_sum"] / pm["tok_s_samples"], 2) if pm["tok_s_samples"] > 0 else 0.0
            provider_diag[pname] = {
                "health": h,
                "circuit": self._circuits[pname].state(),
                "concurrency": self._gates[pname].stats(),
                "metrics": {
                    "requests": pm["requests"],
                    "successes": succ,
                    "errors": pm["errors"],
                    "rate_limits": pm["rate_limits"],
                    "timeouts": pm["timeouts"],
                    "avg_latency_ms": avg_lat,
                    "avg_tokens_per_sec": avg_tps,
                    "total_prompt_tokens": pm["total_prompt_tokens"],
                    "total_completion_tokens": pm["total_completion_tokens"],
                },
            }

        rss_mb = None
        ram_free_mb = None
        try:
            if os.name == "nt":
                import ctypes

                class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                    _fields_ = [
                        ("cb", ctypes.c_uint32),
                        ("PageFaultCount", ctypes.c_uint32),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t),
                    ]

                pmc = _PROCESS_MEMORY_COUNTERS()
                pmc.cb = ctypes.sizeof(pmc)
                proc = ctypes.windll.kernel32.GetCurrentProcess()
                if ctypes.windll.psapi.GetProcessMemoryInfo(proc, ctypes.byref(pmc), pmc.cb):
                    rss_mb = round(pmc.WorkingSetSize / (1024 * 1024), 1)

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
                    ram_free_mb = round(ms.ullAvailPhys / (1024 * 1024), 1)
            else:
                with open("/proc/self/status", "r", encoding="utf-8") as sf:
                    for line in sf:
                        if line.startswith("VmRSS:"):
                            rss_mb = round(int(line.split()[1]) / 1024.0, 1)
                            break
                with open("/proc/meminfo", "r", encoding="utf-8") as mf:
                    for line in mf:
                        if line.startswith("MemAvailable:"):
                            ram_free_mb = round(int(line.split()[1]) / 1024.0, 1)
                            break
        except Exception:
            pass

        with self._lock:
            summary_metrics = {
                "total_requests": self._metrics["total_requests"],
                "deterministic_responses": self._metrics["deterministic_responses"],
                "llm_requests": self._metrics["llm_requests"],
                "cache_hits": self._metrics["cache_hits"],
                "failovers": self._metrics["failovers"],
                "both_providers_failed": self._metrics["both_providers_failed"],
            }

        return {
            "llm_mode": self.settings.mode,
            "provider_chain": chain,
            "primary_provider": chain[0] if chain else "",
            "secondary_provider": chain[1] if len(chain) > 1 else "",
            "enable_failover": self.settings.enable_failover,
            "enable_response_cache": self.settings.enable_response_cache,
            "limits": {
                "max_output_tokens": self.settings.max_output_tokens,
                "max_context_chars": self.settings.max_context_chars,
                "temperature": self.settings.temperature,
                "request_timeout_seconds": self.settings.request_timeout_seconds,
                "groq_request_timeout_seconds": self.settings.groq_timeout_seconds,
                "max_concurrent_self_hosted": self.settings.max_concurrent_requests,
                "max_concurrent_groq": self.settings.groq_max_concurrency,
                "max_queue_size": self.settings.max_queue_size,
                "queue_timeout_seconds": self.settings.queue_timeout_seconds,
            },
            "metrics": summary_metrics,
            "providers": provider_diag,
            "process_rss_mb": rss_mb,
            "host_ram_free_mb": ram_free_mb,
        }

    def close_providers(self) -> None:
        self._shutdown_event.set()
        for prov in self._providers.values():
            prov.close()


class ManagedChatLLM:
    """
    LangChain-compatible LLM facade (exposes `.invoke()` and `.stream()`)
    backed by LLMManager. Existing callers in rag_engine, website_content,
    and conversational_resolver use this seamlessly with zero provider lock-in.
    """

    is_managed_llm = True

    def __init__(self, manager: Optional[LLMManager] = None):
        self._explicit_manager = manager

    @property
    def manager(self) -> LLMManager:
        return self._explicit_manager if self._explicit_manager is not None else get_llm_manager()

    @property
    def model_name(self) -> str:
        return self.manager.active_model_signature()

    def invoke(self, messages: Any, **kwargs) -> AIMessage:
        resp = self.manager.invoke(messages, **kwargs)
        return AIMessage(
            content=resp.content,
            response_metadata={
                "provider": resp.provider,
                "model": resp.model,
                "latency_ms": round(resp.latency_ms, 1),
                "tokens_per_sec": round(resp.tokens_per_sec, 2),
                "token_usage": {
                    "prompt_tokens": resp.prompt_tokens,
                    "completion_tokens": resp.completion_tokens,
                    "total_tokens": resp.total_tokens,
                },
            },
        )

    def stream(self, messages: Any, **kwargs) -> Iterator[AIMessageChunk]:
        for piece in self.manager.stream(messages, **kwargs):
            yield AIMessageChunk(content=piece)


_MANAGER_LOCK = threading.Lock()
_GLOBAL_MANAGER: Optional[LLMManager] = None


def get_llm_manager() -> LLMManager:
    global _GLOBAL_MANAGER
    with _MANAGER_LOCK:
        if _GLOBAL_MANAGER is None:
            _GLOBAL_MANAGER = LLMManager()
        return _GLOBAL_MANAGER


def reset_llm_manager(settings: Optional[LLMSettings] = None) -> LLMManager:
    global _GLOBAL_MANAGER
    with _MANAGER_LOCK:
        if _GLOBAL_MANAGER is not None:
            _GLOBAL_MANAGER.close_providers()
        _GLOBAL_MANAGER = LLMManager(settings=settings)
        return _GLOBAL_MANAGER
