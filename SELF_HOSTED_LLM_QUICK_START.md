# MLRIT Chatbot — Self-Hosted LLM Quick Start

Practical guide to install, configure, start, switch providers, verify offline mode, and roll back the MLRIT Campus Assistant backend on **Groq**, **Ollama (`gpt-oss:20b`)**, or **vLLM (`openai/gpt-oss-20b`)**.

---

## 1. Prerequisites

| Deployment Target | Minimum Runtime | Intended Model | Notes |
|---|---|---|---|
| **Local Windows / Linux Dev** | Ollama `>= 0.40`, Python `3.11–3.13` | `gpt-oss:20b` (`~13.8 GB` MXFP4) | Uses GPU + CPU/RAM offload on 8 GB VRAM laptops |
| **Dedicated Linux GPU Server** | vLLM or Ollama + NVIDIA GPU (`>=24 GB` VRAM ideal) | `openai/gpt-oss-20b` (vLLM) / `gpt-oss:20b` (Ollama) | Bind inference engine to `127.0.0.1` or private VPN |

---

## 2. Install Local Inference & Download `gpt-oss:20b`

### Windows (Ollama)
1. Install Ollama (`ollama --version` — verified with `0.40.26`).
2. Pull the official open-weight model (~13.8 GB):
   ```powershell
   ollama pull gpt-oss:20b
   ollama list
   ```
3. Verify the local API responds:
   ```powershell
   ollama run gpt-oss:20b "State in one sentence what MLRIT is."
   ```

### Linux (`systemd` loopback setup)
```bash
sudo bash deploy/self-hosted/setup-ollama.sh
```
For high-throughput GPU servers (`>=24 GB` VRAM) using vLLM:
```bash
sudo bash deploy/self-hosted/setup-vllm.sh
```

---

## 3. Configure Provider Mode (`chatbot/.env`)

Copy `chatbot/.env.example` (or one of the presets in `deploy/self-hosted/`) to `chatbot/.env`.

### Mode A — Groq Only (Backward Compatible)
```dotenv
LLM_MODE=groq
LLM_PRIMARY_PROVIDER=groq
LLM_SECONDARY_PROVIDER=
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
```

### Mode B — Fully Self-Hosted (Zero Groq Dependency / No API Key Needed)
```dotenv
LLM_MODE=self_hosted
LLM_PRIMARY_PROVIDER=ollama
LLM_SECONDARY_PROVIDER=
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=gpt-oss:20b
OLLAMA_NUM_CTX=4096
OLLAMA_THINK_LEVEL=low
LLM_MAX_OUTPUT_TOKENS=1536
LLM_REQUEST_TIMEOUT_SECONDS=120
LLM_MAX_CONCURRENT_REQUESTS=2
LLM_MAX_QUEUE_SIZE=30
HF_HUB_OFFLINE=1
```

### Mode C — Hybrid Failover (Recommended When Both Are Available)
Use Groq first and fail over automatically to local `gpt-oss:20b` on HTTP 429 / quota exhaustion / model removal / outage (or reverse `LLM_PRIMARY_PROVIDER=ollama` and `LLM_SECONDARY_PROVIDER=groq`):
```dotenv
LLM_MODE=hybrid
LLM_PRIMARY_PROVIDER=groq
LLM_SECONDARY_PROVIDER=ollama
LLM_ENABLE_FAILOVER=true
GROQ_API_KEY=your_groq_api_key_here
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=gpt-oss:20b
```

---

## 4. Start Locally (Windows PowerShell)

1. **Ensure Ollama is serving on loopback (`http://127.0.0.1:11434`):**
   ```powershell
   curl.exe -s http://127.0.0.1:11434/api/tags
   ```
2. **Start FastAPI Chatbot Backend (`http://127.0.0.1:8001`):**
   ```powershell
   cd chatbot
   $env:HF_HUB_OFFLINE='1'
   $env:LLM_MODE='self_hosted'
   $env:LLM_PRIMARY_PROVIDER='ollama'
   .\.venv\Scripts\python.exe -u -m uvicorn main:app --host 127.0.0.1 --port 8001
   ```
3. **Start Next.js Frontend (`http://localhost:3000`):**
   ```powershell
   $env:NEXT_PUBLIC_CHATBOT_URL='http://127.0.0.1:8001'
   npx next dev -p 3000
   ```

---

## 5. Health, Diagnostics & Tests

- **Public health check:**
  ```powershell
  curl.exe -s http://127.0.0.1:8001/health
  ```
- **Protected diagnostics (loopback allowed by default; pass `Authorization: Bearer <DIAGNOSTICS_API_KEY>` when key is set):**
  ```powershell
  curl.exe -s http://127.0.0.1:8001/diagnostics
  curl.exe -s http://127.0.0.1:8001/llm/health
  ```
- **Run provider-switching & regression tests:**
  ```powershell
  cd chatbot
  .\.venv\Scripts\python.exe test_provider_independence.py
  .\.venv\Scripts\python.exe test_manual_issues_regression.py
  .\.venv\Scripts\python.exe test_security_suite.py
  ```

---

## 6. Model Backup & Offline Restore (No Re-Download)

```bash
# Backup Ollama model blobs + SHA-256 checksum
bash deploy/self-hosted/backup-model.sh ./model-backups

# Restore offline on another server
bash deploy/self-hosted/restore-model.sh ./model-backups/gpt-oss-20b-ollama-YYYYMMDD_HHMMSS.tar.zst
```

---

## 7. Instant Rollback to Groq-Only

No code revert, frontend change, or ChromaDB reindex is needed:
1. Update `chatbot/.env` (or copy `deploy/self-hosted/env.groq.example`):
   ```dotenv
   LLM_MODE=groq
   LLM_PRIMARY_PROVIDER=groq
   LLM_SECONDARY_PROVIDER=
   GROQ_API_KEY=your_groq_api_key_here
   ```
2. Restart the FastAPI service:
   - **Windows dev:** restart `uvicorn main:app --host 127.0.0.1 --port 8001`
   - **Linux `systemd`:** `sudo systemctl restart mlrit-chatbot`

---

## 8. Troubleshooting

| Symptom | Check | Resolution |
|---|---|---|
| `Model 'gpt-oss:20b' not pulled` | `ollama list` | Run `ollama pull gpt-oss:20b` |
| Slow responses (>60s) on 8 GB VRAM / 16 GB RAM | `ollama ps` (watch % GPU / CPU split) | Close heavy browsers/IDEs so Windows frees RAM; keep `OLLAMA_THINK_LEVEL=low` and `OLLAMA_NUM_CTX=4096` |
| `LLM_MODE=self_hosted` startup error | Logs from `validate_llm_config()` | Ensure `LLM_PRIMARY_PROVIDER` is `ollama` or `vllm` (not `groq`) |
| `401 Unauthorized` on `/diagnostics` | Request headers | Supply `Authorization: Bearer <DIAGNOSTICS_API_KEY>` (or query from `127.0.0.1` when key is unset) |
| Chatbot widget times out at 60s | Frontend build env | `Chatbot.tsx` now defaults timeout to `125000ms`; configure `NEXT_PUBLIC_CHATBOT_TIMEOUT_MS` if needed |
