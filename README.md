# MLRIT Campus Assistant V2 (`chatbot-final-v2`)

Official **MLR Institute of Technology (MLRIT)** web platform integrated with an intelligent, borderless digital campus assistant powered by **FastAPI**, **Hybrid RAG (ChromaDB + BM25 + RRF + Cross-Encoder Reranking)**, **live `https://mlrit.ac.in` retrieval**, deterministic institutional resolvers, and **Groq LLM (`openai/gpt-oss-20b`)**.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Key Features](#2-key-features)
3. [Technology Stack](#3-technology-stack)
4. [System Architecture](#4-system-architecture)
5. [Local Development Instructions](#5-local-development-instructions)
6. [Required Environment Variables](#6-required-environment-variables)
7. [Vercel Frontend Deployment](#7-vercel-frontend-deployment)
8. [Personal AWS EC2 Backend Deployment](#8-personal-aws-ec2-backend-deployment)
9. [API Endpoint Documentation](#9-api-endpoint-documentation)
10. [Security Considerations](#10-security-considerations)
11. [Known Limitations](#11-known-limitations)
12. [Maintenance Instructions](#12-maintenance-instructions)
13. [Troubleshooting](#13-troubleshooting)
14. [Rollback Instructions](#14-rollback-instructions)

---

## 1. Project Overview

MLRIT Campus Assistant V2 is designed as an official digital guide embedded directly into the MLRIT Next.js site (`components/Chatbot.tsx`). It combines real-time public retrieval from `https://mlrit.ac.in/` with local structured institutional data and department syllabus PDFs—requiring **no Payload CMS or PostgreSQL database credentials** on the chatbot backend.

This repository packages the complete V2 release prepared for independent online demo testing (**Vercel frontend + personal AWS EC2 backend**) ahead of handover to the main MLRIT web development team.

---

## 2. Key Features

- **Redesigned Chatbot UI & Animated Launcher (`components/Chatbot.tsx`):** Green-and-white MLRIT-branded header, circular official logo with fallback, borderless readable assistant messages, inline semantic hyperlinks, responsive layout, minimize/expand/close controls preserving history, accessible keyboard navigation, and rotating invitation prompts.
- **Live Website Retrieval & Automated Discovery (`chatbot/live_website.py`):** Respects `robots.txt`, inspects XML sitemaps and internal links, extracts clean content with TTL caching and SHA-256 change detection, invalidates stale caches automatically, and falls back gracefully if offline.
- **Hybrid RAG Pipeline (`chatbot/hybrid_retriever.py`, `chatbot/rag_engine.py`):** Combines dense ChromaDB vector search (`all-MiniLM-L6-v2`) with BM25 lexical retrieval via Reciprocal Rank Fusion (RRF) and conditional Cross-Encoder reranking (`cross-encoder/ms-marco-MiniLM-L-6-v2`).
- **Multi-Intent & Context-Isolated Routing (`chatbot/chatbot.py`):** Splits compound queries cleanly (`"Tell me about CSE and fees"`), retains persistent department context for genuine follow-ups (`"What are its fees?"`), isolates unrelated college-wide topic switches (`"What are the other activities available in MLRIT?"`) from stale navigation targets, and applies a zero-LLM post-composition validation guard.
- **Spelling Tolerance & Query Normalization (`chatbot/conversational_intelligence.py`):** Corrects academic, campus, and activity typos (`activites`, `strucutre`, `instituion`, `departmnt`, spaced ordinals like `1 st`) prior to multi-intent splitting without distorting acronyms or faculty names.
- **Live Faculty & HOD Resolution (`chatbot/live_faculty.py`):** Queries live `/faculty-search` and `/faculty/<slug>` profiles, resolves verified profile slugs without guessing, supports plural UG/PG HOD queries, and falls back to `lib/faculty.ts`.
- **Interactive Syllabus & Examination Selectors (`chatbot/chatbot.py`, `chatbot/indexes/syllabus_index.py`):** Supports single-exchange and multi-step **Regulation → Department → Semester** flows, year-scoped filtering (`1st`–`4th` year), and official PDF subject page fragment links (`#page=N`), alongside structured Examination selectors.
- **Complete Clubs, Societies & Student Activities Coverage (`chatbot/clubs_resolver.py`, `chatbot/website_content.py`):** Covers all 16 official clubs across 5 categories (`Technical`, `Department`, `Cultural`, `Social Service`, `Society`) plus sports (`/student-life/sports`) and featured campus events (`/chronicles`), distinguishing student activities from research projects and placement CRT training.
- **Committees, Social Media, Campus ID & Fee Verification (`chatbot/committees_resolver.py`, `chatbot/website_resources.py`, `chatbot/website_content.py`):** Resolves statutory committees (Anti-Ragging, SC-ST, ICC, WEC, RTI, IIC, Grievance, Student Counsellor), verified footer social links, **MLID (MLRIT main campus) vs MLRS (MLRITM)** campus distinction, **TG EAPCET** terminology, and dynamic academic-year fee schedules separating tuition from additional and optional charges.
- **Deterministic Fallbacks & Security Guardrails:** Produces readable deterministic answers even during Groq rate limits (`HTTP 429`), protects internal/student/payroll records, refuses prompt-injection and secret-exfiltration attempts, and omits internal source headers, raw timestamps, and `localhost` URLs from user-facing replies.

---

## 3. Technology Stack

- **Frontend:** Next.js `15.4.11`, React `19.3.0`, TypeScript, Tailwind CSS, Framer Motion, Lucide React
- **Website Content / CMS Layer:** Payload CMS `3.90.2`, PostgreSQL adapter, AWS S3 storage adapter
- **Chatbot Backend:** Python (`3.11+` / `3.12` on Ubuntu 24.04), FastAPI, Uvicorn, Pydantic v2, HTTPX
- **AI / Retrieval:** `langchain-groq` (`openai/gpt-oss-20b`), ChromaDB (`all-MiniLM-L6-v2`), `rank-bm25`, `sentence-transformers` Cross-Encoder, PyTorch (CPU-only in production)

---

## 4. System Architecture

```
Visitor Browser (Vercel / Next.js UI — components/Chatbot.tsx)
        │
        ├─ Option A: Direct HTTPS (`NEXT_PUBLIC_CHATBOT_URL=https://api.example.com`)
        └─ Option B: Same-Origin Rewrite (`/chatbot-api/*` -> server-only `CHATBOT_BACKEND_URL`)
        ▼
Nginx Reverse Proxy (HTTPS / TLS, rate limiting 30r/m, blocks /reindex & /docs)
        ▼
FastAPI + Uvicorn (127.0.0.1:8001 — systemd managed, `chatbot/main.py`)
        ├── Conversational Guards, Typo Normalization & Multi-Intent Splitter
        ├── Deterministic / Live Resolvers (Syllabus, Clubs, Faculty/HOD, Committees, Resources, Website Content)
        └── Hybrid RAG Engine (`ChromaDB` + `BM25` + `RRF` + `Cross-Encoder`) ──► Groq LLM (`openai/gpt-oss-20b`)
                ▲                                       ▲
                │                                       │
     Local PDFs (`chatbot/pdfs/*.pdf`)      Live Website (`https://mlrit.ac.in`)
```

---

## 5. Local Development Instructions

### Prerequisites
- Node.js `>= 20.9.0` and `npm`
- **Python `3.11`–`3.13`** (tested on Windows `3.13.14` and Ubuntu `24.04` / Docker `3.12`)
- A Groq API key (`GROQ_API_KEY`)

### Dependency Files Overview
- `chatbot/requirements.txt` — Cross-platform direct runtime bounds (`chromadb>=1.0`, `langchain>=1.0`, `fastapi>=0.115`, `pydantic>=2.10`).
- `chatbot/requirements-ec2.lock` — Exact frozen full lockfile verified on Windows Python `3.13.14`.
- `deploy/demo/requirements-ec2-linux.txt` — Exact Linux EC2 frozen lockfile (installed after CPU-only `torch` via `deploy/demo/setup-ec2.sh`).

### Setup & Run
1. **Install frontend dependencies:**
   ```bash
   npm install
   ```
2. **Create `.env` from `.env.example`** at the repo root (`NEXT_PUBLIC_CHATBOT_URL=http://127.0.0.1:8001`).
3. **Create Python virtual environment and install backend dependencies:**
   ```bash
   cd chatbot
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt        # or: pip install -r requirements-ec2.lock
   # Linux / macOS:
   # source .venv/bin/activate
   # pip install torch --index-url https://download.pytorch.org/whl/cpu
   # pip install -r requirements.txt
   ```
4. **Create `chatbot/.env` from `chatbot/.env.example`** and set `GROQ_API_KEY`.
5. **Start both services:**
   - Convenience launcher: `npm run dev` (`scripts/dev-all.mjs`)
   - Or manually in two terminals:
     ```bash
     # Terminal 1 (Backend on http://127.0.0.1:8001)
     cd chatbot
     python -u main.py

     # Terminal 2 (Frontend on http://localhost:3000)
     npm run dev:web
     ```
6. Verify backend health at `http://127.0.0.1:8001/health`.

---

## 6. Required Environment Variables

> **Security Rule:** Never commit `.env` files, API keys, or `.pem` keys. Only populate real secrets in Vercel Project Settings or EC2's protected env file (`chmod 600`).

### Frontend (Vercel / Next.js)

| Variable | Required | Exposure | Description |
| :--- | :--- | :--- | :--- |
| `NEXT_PUBLIC_CHATBOT_URL` | Option A | Public (build-time) | Full HTTPS origin of your EC2 backend (e.g., `https://api.example.com`). Leave unset in production if using Option B proxy. |
| `CHATBOT_BACKEND_URL` | Option B | Server-only (build-time) | Backend base URL used by `next.config.mjs` `rewrites()` to proxy `/chatbot-api/chat`, `/chatbot-api/chat/stream`, and `/chatbot-api/health`. Never prefix with `NEXT_PUBLIC_`. |
| `NEWS_API_URL` | Recommended | Server/build | External Chronicles news API endpoint (see `.env.example`). |
| `S3_BUCKET`, `AWS_REGION` | Optional | Server-only | Required only if serving CMS media from S3 instead of bundled `public/` assets. |

### Backend (Personal AWS EC2 — `/home/ubuntu/chatbot-v2.env`)

| Variable | Required | Default / Example | Description |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | **Yes** | — | Groq API credential (server-only). |
| `CORS_ORIGINS` | **Yes** (Prod) | `https://your-app.vercel.app` | Comma-separated allowed frontend origins (`*` is for local dev only). |
| `LIVE_WEB_ENABLED` | Recommended | `true` | Enables live retrieval & background discovery against `https://mlrit.ac.in`. |
| `LIVE_WEB_BASE_URL` | Recommended | `https://mlrit.ac.in` | Official MLRIT website base URL (remains `https://mlrit.ac.in` regardless of Vercel demo domain). |
| `LIVE_WEB_TRUSTED_HOSTS` | Recommended | `mlrit.ac.in,www.mlrit.ac.in,files.mlrit.ac.in` | Allowlist for external fetches and downloads. |
| `CHROMA_PERSIST_DIR` | Recommended | `/home/ubuntu/chatbot-v2-data/chroma_db` | Persistent ChromaDB, BM25, and live web cache storage outside Git checkout. |
| `PDF_DIR` | Recommended | `/home/ubuntu/chatbot-final-v2/chatbot/pdfs` | Directory containing official department & IQAC PDFs. |
| `HOST` | Yes | `127.0.0.1` | Bind localhost when fronted by Nginx reverse proxy (`0.0.0.0` only for local dev). |
| `PORT` | Yes | `8001` | FastAPI listen port. |
| `LLM_MODEL` | Optional | `openai/gpt-oss-20b` | Override Groq model identifier if needed. |
| `ANONYMIZED_TELEMETRY` | Recommended | `False` | Disables Chroma telemetry calls. |
| `GROQ_MAX_CONCURRENCY` | Optional | `4` | Max concurrent in-flight Groq requests. |
| `ENABLE_PROFILING` | Optional | `false` | Enables per-stage timing telemetry in backend logs. |

---

## 7. Vercel Frontend Deployment

1. Import `https://github.com/rishikesh-193/chatbot-final-v2` (branch `main`) as a new Vercel project.
2. Build settings:
   - Framework Preset: **Next.js**
   - Install Command: `npm install`
   - Build Command: `npm run build`
3. Configure chatbot connectivity (choose **one**):
   - **Recommended — Direct HTTPS (`Option A`):** Ensure EC2 has Nginx + HTTPS TLS configured on a domain, then set `NEXT_PUBLIC_CHATBOT_URL=https://api.your-domain.com` in Vercel Environment Variables and redeploy (`next.config.mjs` automatically includes its origin in `Content-Security-Policy` `connect-src`).
   - **Same-Origin Proxy (`Option B`):** Leave `NEXT_PUBLIC_CHATBOT_URL` unset (so `Chatbot.tsx` uses `/chatbot-api` in production) and set server-only `CHATBOT_BACKEND_URL=https://api.your-domain.com` (or your EC2 URL) in Vercel Environment Variables, then redeploy so `next.config.mjs` `rewrites()` proxies `/chatbot-api/chat`, `/chatbot-api/chat/stream`, and `/chatbot-api/health`.
4. Note: `next.config.mjs` sets `typescript: { ignoreBuildErrors: true }` due to pre-existing strict TypeScript checks in unrelated map/club UI components; no runtime impact.

---

## 8. Personal AWS EC2 Backend Deployment

Deployment templates tailored for an independent Linux EC2 demo live in `deploy/demo/`:
- `deploy/demo/requirements-ec2-linux.txt` (Linux-safe frozen dependencies derived from `chatbot/requirements-ec2.lock` without Windows-only `colorama` or CUDA `torch` bloat)
- `deploy/demo/setup-ec2.sh`
- `deploy/demo/mlrit-chatbot-v2.service`
- `deploy/demo/nginx-chatbot-v2.conf`

### Instance Sizing Recommendations
- **OS:** Ubuntu `24.04 LTS` (Python `3.12+`)
- **Memory:** Minimum **2 GB RAM** (4 GB RAM / `t3.small` or `t3.medium` recommended) + 2 GB swap to load SentenceTransformer + Cross-Encoder models comfortably alongside OS/Nginx.
- **Storage:** Minimum **15–20 GB EBS** (even with CPU-only PyTorch, HuggingFace models + ChromaDB + system packages require ~4–6 GB).
- **Security Group:** Allow inbound `22` (your IP), `80` (HTTP), and `443` (HTTPS). Keep port `8001` closed to the public internet when using Nginx.

### Step-by-Step EC2 Setup (Do Not Run Against Official Production EC2)
1. **Clone the repository:**
   ```bash
   git clone https://github.com/rishikesh-193/chatbot-final-v2.git /home/ubuntu/chatbot-final-v2
   ```
2. **Run setup script (installs CPU-only PyTorch, Linux deps, persistent ChromaDB dir, and systemd unit):**
   ```bash
   cd /home/ubuntu/chatbot-final-v2
   sudo bash deploy/demo/setup-ec2.sh
   ```
   > Why CPU-only PyTorch? Installing default PyPI `torch` downloads multi-gigabyte NVIDIA CUDA libraries unused on CPU EC2 instances. `setup-ec2.sh` installs `torch` from `https://download.pytorch.org/whl/cpu` first before `deploy/demo/requirements-ec2-linux.txt`.
3. **Configure backend secrets:**
   Edit `/home/ubuntu/chatbot-v2.env` (`chmod 600`):
   ```env
   GROQ_API_KEY=<your_key>
   CORS_ORIGINS=https://your-vercel-app.vercel.app
   LIVE_WEB_TRUSTED_HOSTS=mlrit.ac.in,www.mlrit.ac.in,files.mlrit.ac.in
   ```
4. **Configure Nginx + Rate Limiting + HTTPS:**
   ```bash
   echo 'limit_req_zone $binary_remote_addr zone=chatbot_v2:10m rate=30r/m;' | sudo tee /etc/nginx/conf.d/chatbot-v2-rate.conf
   sudo cp deploy/demo/nginx-chatbot-v2.conf /etc/nginx/sites-available/mlrit-chatbot-v2
   # Replace YOUR_EC2_API_DOMAIN inside the Nginx config with your API subdomain
   sudo ln -s /etc/nginx/sites-available/mlrit-chatbot-v2 /etc/nginx/sites-enabled/mlrit-chatbot-v2
   sudo nginx -t && sudo systemctl reload nginx
   sudo certbot --nginx -d api.your-domain.com
   ```
5. **Start and verify the backend:**
   ```bash
   sudo systemctl start mlrit-chatbot-v2
   sudo systemctl status mlrit-chatbot-v2
   curl -fsS http://127.0.0.1:8001/health
   # First start indexes chatbot/pdfs into /home/ubuntu/chatbot-v2-data/chroma_db
   ```
6. **View logs:**
   ```bash
   sudo journalctl -u mlrit-chatbot-v2 -f
   ```

---

## 9. API Endpoint Documentation

- **`POST /chat`**
  - Request JSON: `{ "message": string, "session_id"?: string, "conversation_history"?: [{"role": "user"|"assistant", "content": string}] }` (max request body: `64 KB`; app-level IP rate limit: `60 req/min`).
  - Response JSON: `{ "answer", "sources", "navigation_target", "navigation_url", "entities", "syllabus_ui", "clubs_ui", "confidence", "query_type", "session_id" }`.
- **`POST /chat/stream`**
  - Same request contract; returns `text/event-stream` SSE events (`token` chunks followed by final `done` payload).
- **`GET /health`**
  - Returns `{ "status": "healthy" | "degraded", "pdf_count", "vector_count", "pdf_dir", "chroma_dir", "uptime_seconds" }`.
- **`GET /routes`**
  - Returns registered `WEBSITE_ROUTES` and route count.
- **`POST /reindex`**
  - Re-indexes all PDFs under `PDF_DIR` and rebuilds BM25 (`blocked from public internet in Nginx configs`).

---

## 10. Security Considerations

- **Origin & CSP Enforcement:** Restrict `CORS_ORIGINS` strictly to your Vercel/production domain(s). `next.config.mjs` derives `connect-src` from env vars and omits `127.0.0.1` / `localhost` in production builds.
- **Public Proxy Surface:** `deploy/demo/nginx-chatbot-v2.conf` and `next.config.mjs` proxy only `/chat`, `/chat/stream`, and `/health`, returning `403` for `/reindex`, `/docs`, `/openapi.json`, and `/redoc`.
- **Rate Limiting & Payload Caps:** FastAPI enforces `64 KB` max body size, `60 req/min` per client IP, session cap (`5000` sessions, `1h` TTL), and Nginx applies `limit_req` (`30r/m`).
- **Prompt Injection & Data Privacy Guards:** `conversational_intelligence.py` and `chatbot.py` block system-prompt probes, secret extraction attempts, and private student/faculty payroll queries before retrieval/LLM invocation, and sanitize untrusted live HTML inputs.

---

## 11. Known Limitations

- **Live Website Structure Changes:** Major HTML structural changes on `https://mlrit.ac.in/` or newly added client-only JS widgets may temporarily reduce live extraction fidelity, falling back to cached pages and local structured files.
- **Groq Quota / Rate Limits (`HTTP 429`):** High traffic or strict free-tier RPM/TPM limits trigger deterministic fallbacks cleanly for core topics (`syllabus`, `clubs`, `activities`, `fees`, `eligibility`, `facilities`, `rankings`, `about`, `campus`, `committees`, `faculty/HODs`), while open-ended RAG queries fall back to structured extracts.
- **Pre-existing Frontend Strict TS Errors:** Unrelated frontend files (`app/(frontend)/campus/transport/TransportRouteMap.tsx`, club pages) rely on `typescript: { ignoreBuildErrors: true }` in `next.config.mjs` during `next build`.
- **In-Memory Session Store:** FastAPI stores active chat history in process memory; multi-worker Uvicorn scaling without sticky sessions or shared Redis storage would isolate session history across workers (keep `1` worker on small EC2 instances, which also prevents duplicating embedding model RAM).

---

## 12. Maintenance Instructions

- **Updating Syllabus/Policy PDFs:** Replace or add PDFs in `chatbot/pdfs/` and restart `mlrit-chatbot-v2` (ChromaDB incremental sync detects SHA-256 changes automatically on startup).
- **Updating Code on EC2:**
  ```bash
  cd /home/ubuntu/chatbot-final-v2
  git pull origin main
  sudo systemctl restart mlrit-chatbot-v2
  ```
- **Frontend Updates on Vercel:** Pushing commits to `main` on GitHub automatically triggers a Vercel preview/production rebuild.

---

## 13. Troubleshooting

- **Browser shows CORS error calling EC2 directly:** Verify `CORS_ORIGINS` in `/home/ubuntu/chatbot-v2.env` matches the exact Vercel URL (including `https://`, no trailing slash), restart `mlrit-chatbot-v2`, or switch to Option B (`CHATBOT_BACKEND_URL` proxy).
- **Browser blocks HTTP backend (`Mixed Content`):** Either enable HTTPS with Nginx + Certbot on EC2 (`Option A`) or use the server-side Vercel rewrite (`Option B`).
- **ChromaDB telemetry warnings or permission error:** Ensure `ANONYMIZED_TELEMETRY=False` and `ubuntu` owns `/home/ubuntu/chatbot-v2-data/chroma_db`.
- **Out-of-memory during `pip install` or model load:** Verify CPU-only PyTorch was used, keep Uvicorn at single worker, and ensure at least 2 GB swap is enabled on small EC2 instances.
- **Frontend reports unreachable after 60s (`TimeoutError`):** Check `sudo systemctl status mlrit-chatbot-v2` and `journalctl -u mlrit-chatbot-v2 -n 100` (cold model download on first run can take ~1–2 minutes).

---

## 14. Rollback Instructions

### EC2 Backend Rollback
1. Stop service: `sudo systemctl stop mlrit-chatbot-v2`
2. Check out previous stable commit: `git checkout <previous-commit-hash>`
3. Restart service: `sudo systemctl start mlrit-chatbot-v2`
4. Confirm health: `curl -fsS http://127.0.0.1:8001/health`

*(Persistent `/home/ubuntu/chatbot-v2-data/chroma_db` and `/home/ubuntu/chatbot-v2.env` live outside the repo checkout and remain intact across Git checkouts.)*

### Vercel Frontend Rollback
1. Open **Vercel Dashboard → Project → Deployments**.
2. Locate the prior healthy deployment and click **Promote to Production** (or **Instant Rollback**).

---

## Pre-Handover Repository References

- **Official Team Repository (`origin`):** Unmodified — demo changes remain isolated on `final-v2`.
- **Previous Approved Snapshot (`final-version`):** Preserved untouched.
