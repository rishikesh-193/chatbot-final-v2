# MLRIT College Assistant — Final Version

Official MLR Institute of Technology (MLRIT) web platform integrated with an intelligent AI campus assistant built using FastAPI, Hybrid RAG (ChromaDB + BM25 + RRF + Cross-Encoder Reranking), live `https://mlrit.ac.in/` website retrieval, and Groq LLM (`openai/gpt-oss-20b`).

---

## Features & Architecture

### Key Capabilities
- **Live Website Retrieval (`chatbot/live_website.py`):** Respects `robots.txt`, inspects XML sitemaps and internal links, caches extracted pages with TTL and SHA-256 content hashes, invalidates caches on content change, and strips untrusted prompt-injection payloads.
- **Hybrid RAG Pipeline (`chatbot/hybrid_retriever.py`, `chatbot/rag_engine.py`):** Combines dense ChromaDB vector search (`all-MiniLM-L6-v2` embeddings over indexed department PDFs and live website chunks) with BM25 lexical search via Reciprocal Rank Fusion (RRF) and conditional Cross-Encoder reranking (`ms-marco-MiniLM-L-6-v2`).
- **Live Faculty & HOD Resolution (`chatbot/live_faculty.py`):** Queries live `/faculty-search` and `/faculty/<slug>` profiles first, falling back gracefully to parsed frontend records (`lib/faculty.ts`) when offline.
- **Complete Student Clubs & Societies Coverage (`chatbot/clubs_resolver.py`):** Dynamically parses `lib/clubs.ts`, custom club detail pages, and live `/campus/clubs` + `/campus/clubs/<id>` pages across all 16 clubs and 5 categories (`Technical`, `Department`, `Cultural`, `Social Service`, `Society`) with fuzzy typo matching, sub-intent answers (activities, events, coordinators, joining), and interactive UI club chips.
- **Interactive Syllabus & Examination Selectors (`chatbot/chatbot.py`, `components/Chatbot.tsx`, `components/ExaminationSelector.tsx`):**
  - Multi-turn interactive **Regulation → Department → Semester → Official PDF** flow supporting year filtering (`1st`–`4th` year), ordinal/spacing normalization (`"1 st year syllabus"`), and spelling tolerance (`"3rd year syallabus"`).
  - Structured **Course → Regulation → Semester** examination flow.
- **Structured Fast Paths & Deterministic Fallbacks (`chatbot/response_formatter.py`, `chatbot/website_content.py`):** Clean deterministic responses for EAMCET 2025-26 cutoffs, department overviews, placement statistics (`PlacementIndex`), founder/internal governance pages, eligibility, facilities, rankings, and rate-limit (`HTTP 429`) / offline fallbacks free of internal source headers or raw timestamps.

### High-Level Request Flow
1. User sends a message in `components/Chatbot.tsx` → `POST /chat` (`chatbot/main.py`).
2. `CollegeAssistant._route_message()` (`chatbot/chatbot.py`) checks greetings, Scope Gate / off-topic guards, scenario advisories, interactive **Syllabus Flow**, **ClubsResolver**, pure navigation, **Department Overview**, **EAMCET Closing Ranks**, live **HOD / Faculty Lookup**, **Administration Directory**, placements/structured website topics, and finally **Hybrid RAG + Groq**.
3. Responses are sanitized cleanly (`response_formatter.py`), enriched with navigable links (`EntityRegistry`) or interactive selectors (`syllabus_ui`, `clubs_ui`), and returned to the React widget while preserving structured `sources` metadata internally.

---

## Technology Stack

- **Frontend:** Next.js `15.4.11`, React `19.3.0`, TypeScript, Tailwind CSS, Framer Motion, Lucide React
- **CMS & Storage (Website):** Payload CMS `3.90.2`, PostgreSQL (`@payloadcms/db-postgres`), S3 Storage (`@payloadcms/storage-s3`)
- **Chatbot Backend:** Python, FastAPI, Uvicorn, Pydantic v2, HTTPX
- **AI / Retrieval:** LangChain, `langchain-groq` (`openai/gpt-oss-20b`), ChromaDB (`all-MiniLM-L6-v2`), `rank-bm25`, `sentence-transformers` Cross-Encoder

---

## Local Installation & Startup

### 1. Prerequisites
- Node.js `>= 20.9.0` and `npm`
- Python `3.11+` (tested with Python `3.13`)
- A Groq API key (`GROQ_API_KEY`)

### 2. Install Frontend Dependencies
```bash
npm install
```

### 3. Install Chatbot Backend Dependencies
```bash
cd chatbot
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
# Or for exact frozen production environment compatibility:
# pip install -r requirements-ec2.lock
```

### 4. Configure Environment Variables
Copy templates and populate secrets locally (never commit `.env` files):

- Root `.env.example` → `.env`:
  ```env
  NEXT_PUBLIC_CHATBOT_URL=http://127.0.0.1:8001
  NEWS_API_URL=https://mlrit-news-worker.lingamaditya3669.workers.dev
  AWS_REGION=ap-south-1
  # S3_BUCKET=... (optional for local dev; uses public/uploads when unset)
  ```

- Backend `chatbot/.env.example` → `chatbot/.env`:
  ```env
  GROQ_API_KEY=your_groq_api_key_here
  LIVE_WEB_ENABLED=true
  LIVE_WEB_BASE_URL=https://mlrit.ac.in
  CHROMA_PERSIST_DIR=./chroma_db
  PDF_DIR=./pdfs
  HOST=0.0.0.0
  PORT=8001
  CORS_ORIGINS=*
  ```

> In production, set `CORS_ORIGINS` to your exact domain(s), e.g., `https://mlrit.ac.in,https://www.mlrit.ac.in`.

### 5. Run Locally
Start both services:

```bash
# Terminal 1 — FastAPI Chatbot Backend (http://127.0.0.1:8001)
cd chatbot
.\.venv\Scripts\python.exe -u main.py

# Terminal 2 — Next.js Frontend (http://localhost:3000)
npm run dev:web
```

Or launch both together via the convenience script:
```bash
npm run dev
```

Verify backend health at `http://127.0.0.1:8001/health`.

---

## Testing Instructions

### Backend Regression Suites
Run from the repository root with the chatbot virtual environment:

```bash
# 16-club coverage, typos, sub-intents, categories, live discovery & offline/429
chatbot/.venv/Scripts/python.exe chatbot/test_clubs_complete.py

# Manual issue regressions (syllabus flow, EAMCET precedence, clean fallbacks, dept overviews)
chatbot/.venv/Scripts/python.exe chatbot/test_manual_issues_regression.py

# Core 74-query regression suite
chatbot/.venv/Scripts/python.exe chatbot/run_regression_suite.py

# Live mlrit.ac.in retrieval, discovery, caching, prompt-injection & fallback tests
chatbot/.venv/Scripts/python.exe chatbot/test_live_website_retrieval.py

# Founder, legacy & internal governance page coverage
chatbot/.venv/Scripts/python.exe chatbot/test_founder_governance_pages.py

# Placement data consistency checks across all sources
chatbot/.venv/Scripts/python.exe chatbot/test_placement_consistency.py
```

### Frontend TypeScript & Build Verification
```bash
npx tsc --noEmit
npm run build
```

---

## EC2 Deployment Overview

Production deployment artifacts live under `deploy/`:
- **Website deploy (`deploy/deploy.sh`):** Installs Node dependencies (`npm ci`), runs Payload migrations, syncs `public/` assets to S3 (`deploy/sync-public-to-s3.mjs`), builds Next.js, restarts PM2 (`mlrit`), and runs `deploy/chatbot/update.sh`.
- **Chatbot systemd setup (`deploy/chatbot/setup.sh`, `deploy/chatbot/mlrit-chatbot.service`):**
  1. Creates `/home/ubuntu/chatbot-venv` with CPU-only PyTorch and installs `chatbot/requirements.txt` (or `chatbot/requirements-ec2.lock`).
  2. Stores secrets in `/home/ubuntu/mlrit-chatbot.env` (`chmod 600`), including `GROQ_API_KEY` and restricted `CORS_ORIGINS=https://mlrit.ac.in,https://www.mlrit.ac.in`.
  3. Serves the chatbot behind Nginx (`deploy/nginx/chatbot.conf`, `deploy/nginx/chatbot-rate.conf`) proxying `/chatbot-api/` to `127.0.0.1:8001`.
