import hmac
import json
import logging
import os
import re
import threading
import time
import uuid
from contextlib import asynccontextmanager
from typing import List, Optional, Dict, Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.concurrency import iterate_in_threadpool
from pydantic import BaseModel, Field, field_validator

from config import (
    HOST,
    PORT,
    CORS_ORIGINS,
    GROQ_API_KEY,
    WEBSITE_ROUTES,
    DIAGNOSTICS_API_KEY,
    DIAGNOSTICS_ALLOW_LOCALHOST,
    validate_llm_config,
)
from chatbot import CollegeAssistant
from llm_provider import get_llm_manager
from profiler import RequestProfiler

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# Security and DoS controls
MAX_BODY_BYTES = 65536  # 64 KB max payload size
_RATE_LIMIT_WINDOW = 60.0  # 1 minute window
_RATE_LIMIT_MAX = 60  # max 60 requests per minute per IP
_ip_request_history: Dict[str, List[float]] = {}
_rate_limit_lock = threading.Lock()

# Trusted Proxies: Only parse X-Forwarded-For if request.client.host is explicitly trusted
# In single-instance deployment, default is direct peer IP.
_TRUSTED_PROXIES = set(filter(None, [ip.strip() for ip in os.getenv("TRUSTED_PROXIES", "127.0.0.1,::1").split(",")]))


def _get_client_ip(request: Request) -> str:
    """Safely extract client IP, preventing spoofing via arbitrary X-Forwarded-For headers."""
    peer_ip = request.client.host if request.client else "unknown"
    if _TRUSTED_PROXIES and peer_ip in _TRUSTED_PROXIES:
        xff = request.headers.get("x-forwarded-for")
        if xff:
            client_ip = xff.split(",")[0].strip()
            if client_ip:
                return client_ip
    return peer_ip

# Global chatbot instance
assistant: Optional[CollegeAssistant] = None

# In-memory session storage with expiration & bounded cleanup
SESSION_TTL_SECONDS = 3600.0  # 1-hour idle expiration
MAX_SESSIONS_COUNT = 5000     # Cap active sessions to prevent unbounded memory usage
sessions: Dict[str, Dict[str, Any]] = {}
_session_lock = threading.Lock()


def _cleanup_expired_sessions() -> None:
    """Purge sessions inactive for longer than SESSION_TTL_SECONDS to avoid memory leaks."""
    now = time.time()
    with _session_lock:
        expired = [sid for sid, data in sessions.items() if (now - data.get("last_active", 0)) > SESSION_TTL_SECONDS]
        for sid in expired:
            sessions.pop(sid, None)
        if len(sessions) > MAX_SESSIONS_COUNT:
            sorted_sids = sorted(sessions.keys(), key=lambda sid: sessions[sid].get("last_active", 0))
            for sid in sorted_sids[: len(sessions) - MAX_SESSIONS_COUNT]:
                sessions.pop(sid, None)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize the chatbot on startup and clean up on shutdown."""
    global assistant
    logger.info("Starting MLRIT Chatbot API...")
    cfg_check = validate_llm_config()
    for w in cfg_check.get("warnings", []):
        logger.warning(f"LLM configuration warning: {w}")
    if not cfg_check.get("valid", True):
        err_msg = "; ".join(cfg_check.get("errors", []))
        logger.error(f"Invalid LLM configuration: {err_msg}")
        raise RuntimeError(f"Invalid LLM configuration: {err_msg}")

    mgr = get_llm_manager()
    logger.info(
        "LLM orchestration ready: mode=%s chain=%s",
        cfg_check["mode"],
        "->".join(mgr.resolve_provider_chain()),
    )
    try:
        assistant = CollegeAssistant()
        if getattr(assistant, "syllabus_index", None):
            assistant.syllabus_index.start_background_prewarm()
        logger.info("CollegeAssistant initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize CollegeAssistant: {e}")
        # Don't crash the server — allow degraded mode
        assistant = None
    yield
    logger.info("Shutting down MLRIT Chatbot API...")
    try:
        get_llm_manager().close_providers()
    except Exception:
        pass


# Initialize FastAPI app
app = FastAPI(
    title="MLRIT College AI Chatbot API",
    description="Production-ready RAG-powered chatbot for MLR Institute of Technology",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
# Wildcard origin + allow_credentials=True is an invalid combination per the CORS
# spec — browsers reject it outright. This frontend never sends credentialed
# requests to the chatbot, so it's safe to disable credentials specifically when
# CORS_ORIGINS is left at its default "*" (local dev); production deployments
# should set CORS_ORIGINS to the real site origin(s) explicitly.
_cors_is_wildcard = CORS_ORIGINS == ["*"]
if _cors_is_wildcard:
    logger.warning(
        "CORS_ORIGINS is '*' — fine for local development, but must be set to the "
        "exact production frontend origin(s) (e.g. https://mlrit.ac.in) before deployment."
    )
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=not _cors_is_wildcard,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Request / Response Models ────────────────────────────────────────────────

class ConversationTurn(BaseModel):
    role: str = Field(..., description="'user' or 'assistant'")
    content: str = Field(..., description="Message content")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="User message")
    session_id: str = Field(default_factory=lambda: f"sess_{uuid.uuid4().hex}", description="Session identifier")
    conversation_history: Optional[List[ConversationTurn]] = Field(
        default=None, description="Previous conversation turns"
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        if "\x00" in v:
            raise ValueError("Null bytes are not allowed in messages")
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty or whitespace only")
        return cleaned

    @field_validator("session_id", mode="before")
    @classmethod
    def validate_session_id(cls, v: Any) -> str:
        if v is None or v == "default" or (isinstance(v, str) and not v.strip()):
            return f"sess_{uuid.uuid4().hex}"
        if not isinstance(v, str):
            raise ValueError("Invalid session_id format. Must be a string.")
        cleaned = v.strip()
        if not re.match(r"^[A-Za-z0-9_\-]{3,128}$", cleaned):
            raise ValueError("Invalid session_id format. Must be 3-128 alphanumeric characters, hyphens, or underscores.")
        return cleaned


class EntityLink(BaseModel):
    label: str
    url: str


class ChatResponse(BaseModel):
    answer: str
    sources: List[Any] = []
    navigation_target: Optional[str] = None
    navigation_url: Optional[str] = None
    entities: List[EntityLink] = []
    syllabus_ui: Optional[Dict[str, Any]] = None
    clubs_ui: Optional[Dict[str, Any]] = None
    confidence: float = 0.0
    query_type: str = "general"
    session_id: str


class ReindexResponse(BaseModel):
    success: bool
    message: str
    chunk_count: int


class HealthResponse(BaseModel):
    status: str
    pdf_count: int
    vector_count: int
    pdf_dir: str
    chroma_dir: str
    uptime_seconds: float
    llm_mode: Optional[str] = None
    primary_provider: Optional[str] = None
    secondary_provider: Optional[str] = None
    llm_ready: Optional[bool] = None


def _require_admin_access(request: Request) -> None:
    """Protect diagnostics and administrative endpoints against unauthorized public access."""
    if DIAGNOSTICS_API_KEY:
        auth_header = (request.headers.get("authorization") or "").strip()
        bearer = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
        x_key = (request.headers.get("x-api-key") or "").strip()
        supplied = bearer or x_key
        if not supplied or not hmac.compare_digest(supplied, DIAGNOSTICS_API_KEY):
            raise HTTPException(status_code=401, detail="Unauthorized: valid admin/diagnostics API key required.")
        return

    # Key unset: allow direct loopback (or FastAPI TestClient) only unless X-Forwarded-For indicates a remote caller
    if DIAGNOSTICS_ALLOW_LOCALHOST:
        peer = request.client.host if request.client else ""
        xff = (request.headers.get("x-forwarded-for") or "").strip()
        first_xff = xff.split(",")[0].strip() if xff else ""
        loopback_hosts = {"127.0.0.1", "::1", "testclient"}
        if peer in loopback_hosts and (not first_xff or first_xff in loopback_hosts):
            return

    raise HTTPException(status_code=403, detail="Forbidden: diagnostics endpoint is restricted.")


# Track startup time
_start_time = time.time()


# ─── Middleware ───────────────────────────────────────────────────────────────

@app.middleware("http")
async def security_and_logging_middleware(request: Request, call_next):
    """Enforces request body size limits, rate limits per IP, and logs execution timing."""
    # 1. DoS Mitigation: Request body size limit (64 KB)
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_BODY_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Payload too large. Maximum request size is 64KB."},
                )
        except ValueError:
            pass

    # 2. Defense-in-Depth Rate Limiting per IP
    client_ip = _get_client_ip(request)
    now = time.time()
    cutoff = now - _RATE_LIMIT_WINDOW
    with _rate_limit_lock:
        timestamps = [t for t in _ip_request_history.get(client_ip, []) if t > cutoff]
        if len(timestamps) >= _RATE_LIMIT_MAX:
            logger.warning(f"Rate limit exceeded for client IP: {client_ip}")
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Maximum 60 requests per minute allowed."},
            )
        timestamps.append(now)
        _ip_request_history[client_ip] = timestamps

    start = time.time()
    response = await call_next(request)
    duration = round((time.time() - start) * 1000, 2)
    logger.info(f"{request.method} {request.url.path} → {response.status_code} ({duration}ms)")
    return response


# ─── Exception Handlers ──────────────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again."},
    )


# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """
    Main chat endpoint. Accepts a user message and returns an AI-generated response.

    - Handles navigation, department-specific, and general queries
    - Maintains conversation context per session
    - Returns sources from PDF documents when available
    """
    if assistant is None:
        raise HTTPException(
            status_code=503,
            detail="Chatbot is not available. Please try again later.",
        )

    session_id = request.session_id or f"sess_{uuid.uuid4().hex}"
    _cleanup_expired_sessions()

    # Build conversation history from request or session storage
    if request.conversation_history is not None:
        history = [{"role": t.role, "content": t.content} for t in request.conversation_history]
    else:
        with _session_lock:
            sess_entry = sessions.get(session_id)
            if sess_entry and (time.time() - sess_entry.get("last_active", 0) <= SESSION_TTL_SECONDS):
                history = list(sess_entry.get("history", []))
            else:
                history = []

    try:
        # Phase 1 instrumentation (see profiler.py) — a no-op when ENABLE_PROFILING
        # is unset/false, so this changes nothing about the response or its timing.
        profiler = RequestProfiler(query=request.message)
        result = await assistant.chat(
            message=request.message,
            session_id=session_id,
            conversation_history=history,
            profiler=profiler,
        )

        # Update session history
        history.append({"role": "user", "content": request.message})
        history.append({"role": "assistant", "content": result["answer"]})

        # Keep only last 20 turns to prevent memory bloat
        if len(history) > 20:
            history = history[-20:]
        with _session_lock:
            sessions[session_id] = {
                "history": history,
                "last_active": time.time(),
            }

        raw_sources = result.get("sources", [])
        normalized_sources = []
        for s in raw_sources:
            if isinstance(s, dict):
                normalized_sources.append(s)
            elif isinstance(s, str):
                normalized_sources.append({"source": s, "file": s, "page": 1, "department": "General", "snippet": s})

        return ChatResponse(
            answer=result["answer"],
            sources=normalized_sources,
            navigation_target=result.get("navigation_target"),
            navigation_url=result.get("navigation_url"),
            entities=result.get("entities", []),
            syllabus_ui=result.get("syllabus_ui"),
            clubs_ui=result.get("clubs_ui"),
            confidence=result.get("confidence", 0.5),
            query_type=result.get("query_type", "general"),
            session_id=session_id,
        )

    except Exception as e:
        logger.error(f"Chat error for session {session_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to process your message. Please try again.",
        )


@app.post("/chat/stream")
async def chat_stream_endpoint(request: ChatRequest):
    """
    Streaming counterpart to /chat — Server-Sent Events (SSE). Each event's
    `data:` payload is a JSON object shaped like the token/done dicts yielded
    by CollegeAssistant.chat_stream (see chatbot.py). Session history handling
    mirrors /chat exactly, just recorded after the stream completes.
    """
    if assistant is None:
        raise HTTPException(status_code=503, detail="Chatbot is not available. Please try again later.")

    session_id = request.session_id or f"sess_{uuid.uuid4().hex}"
    _cleanup_expired_sessions()
    if request.conversation_history is not None:
        history = [{"role": t.role, "content": t.content} for t in request.conversation_history]
    else:
        with _session_lock:
            sess_entry = sessions.get(session_id)
            if sess_entry and (time.time() - sess_entry.get("last_active", 0) <= SESSION_TTL_SECONDS):
                history = list(sess_entry.get("history", []))
            else:
                history = []

    async def event_source():
        final_answer = ""
        # Phase 1 instrumentation (see profiler.py) — best-effort for the streaming
        # path, per the same no-op-when-disabled contract as /chat above. Reporting
        # happens inside chat_stream's own worker thread once the stream ends, so
        # nothing here needs to change about the generator/threading logic.
        stream_profiler = RequestProfiler(query=request.message)
        try:
            async for event in iterate_in_threadpool(
                assistant.chat_stream(request.message, session_id, history, profiler=stream_profiler)
            ):
                if event["type"] == "done":
                    final_answer = event.get("answer", "")
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            logger.error(f"Chat stream error for session {session_id}: {e}", exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'message': 'Failed to process your message. Please try again.'})}\n\n"
            return

        history.append({"role": "user", "content": request.message})
        history.append({"role": "assistant", "content": final_answer})
        with _session_lock:
            sessions[session_id] = {
                "history": history[-20:],
                "last_active": time.time(),
            }

    return StreamingResponse(event_source(), media_type="text/event-stream")


@app.post("/reindex", response_model=ReindexResponse)
async def reindex_endpoint(request: Request):
    """
    Trigger a full reindex of all PDF documents.
    Use this after adding new PDFs to the pdfs/ directory.
    """
    _require_admin_access(request)
    if assistant is None:
        raise HTTPException(status_code=503, detail="Chatbot is not available.")

    try:
        result = assistant.reindex_pdfs()
        return ReindexResponse(
            success=result["success"],
            message=result["message"],
            chunk_count=result["chunk_count"],
        )
    except Exception as e:
        logger.error(f"Reindex error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Reindex failed: {str(e)}")


@app.get("/health", response_model=HealthResponse)
async def health_endpoint():
    """
    Health check endpoint. Returns system status, PDF count, and vector store stats.
    """
    uptime = round(time.time() - _start_time, 2)

    if assistant is None:
        summary = get_llm_manager().get_health_summary(probe_local=False)
        return HealthResponse(
            status="degraded",
            pdf_count=0,
            vector_count=0,
            pdf_dir="./pdfs",
            chroma_dir="./chroma_db",
            uptime_seconds=uptime,
            llm_mode=summary.get("llm_mode"),
            primary_provider=summary.get("primary_provider"),
            secondary_provider=summary.get("secondary_provider"),
            llm_ready=summary.get("llm_ready"),
        )

    info = assistant.get_health_info()
    return HealthResponse(
        status=info.get("status", "unknown"),
        pdf_count=info.get("pdf_count", 0),
        vector_count=info.get("vector_count", 0),
        pdf_dir=info.get("pdf_dir", "./pdfs"),
        chroma_dir=info.get("chroma_dir", "./chroma_db"),
        uptime_seconds=uptime,
        llm_mode=info.get("llm_mode"),
        primary_provider=info.get("primary_provider"),
        secondary_provider=info.get("secondary_provider"),
        llm_ready=info.get("llm_ready"),
    )


@app.get("/diagnostics")
async def diagnostics_endpoint(request: Request):
    """Protected operational diagnostics: provider health, circuits, queues, throughput & memory."""
    _require_admin_access(request)
    uptime = round(time.time() - _start_time, 2)
    diag = get_llm_manager().get_diagnostics(probe_providers=True)
    diag["uptime_seconds"] = uptime
    if assistant is not None:
        try:
            diag["vector_count"] = assistant.vector_store.get_collection_count()
        except Exception:
            diag["vector_count"] = 0
    return diag


@app.get("/llm/health")
async def llm_health_endpoint(request: Request):
    """Protected live LLM provider health probe."""
    _require_admin_access(request)
    return get_llm_manager().get_health_summary(probe_local=True)


@app.get("/routes")
async def routes_endpoint():
    """
    Return all configured website routes.
    Useful for the frontend to know available navigation targets.
    """
    return {
        "routes": WEBSITE_ROUTES,
        "count": len(WEBSITE_ROUTES),
    }


@app.get("/")
async def root():
    """Root endpoint — API info."""
    return {
        "name": "MLRIT College AI Chatbot API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "chat": "POST /chat",
            "reindex": "POST /reindex",
            "health": "GET /health",
            "routes": "GET /routes",
            "docs": "GET /docs",
        },
    }


# ─── Entry Point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logger.info(f"Starting server on {HOST}:{PORT}")
    uvicorn.run(
        "main:app",
        host=HOST,
        port=PORT,
        reload=False,
        log_level="info",
        access_log=True,
    )
