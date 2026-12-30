#!/usr/bin/env bash
# Safe health-check probe for MLRIT Chatbot FastAPI Gateway + Self-Hosted LLM runtime.
set -euo pipefail

API_URL="${CHATBOT_API_URL:-http://127.0.0.1:8001}"
DIAG_KEY="${DIAGNOSTICS_API_KEY:-}"

echo "=== FastAPI /health ==="
curl -fsS "${API_URL}/health"
echo ""

echo "=== FastAPI /diagnostics ==="
if [ -n "$DIAG_KEY" ]; then
  curl -fsS -H "Authorization: Bearer ${DIAG_KEY}" "${API_URL}/diagnostics"
else
  curl -fsS "${API_URL}/diagnostics"
fi
echo ""
