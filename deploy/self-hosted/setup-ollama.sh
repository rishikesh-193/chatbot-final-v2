#!/usr/bin/env bash
# Install Ollama on Ubuntu/Debian Linux, bind strictly to 127.0.0.1, and pull gpt-oss:20b.
# Inspect before running in production. Does NOT touch firewall rules or public ports.
set -euo pipefail

echo "[1/4] Installing Ollama runtime..."
curl -fsSL https://ollama.com/install.sh | sh

echo "[2/4] Configuring systemd loopback override (127.0.0.1:11434)..."
sudo mkdir -p /etc/systemd/system/ollama.service.d
cat <<'EOF' | sudo tee /etc/systemd/system/ollama.service.d/override.conf >/dev/null
[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
Environment="OLLAMA_KEEP_ALIVE=10m"
Environment="OLLAMA_NUM_PARALLEL=2"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now ollama

echo "[3/4] Waiting for local Ollama daemon..."
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

echo "[4/4] Pulling openai/gpt-oss:20b (~13.8 GB)..."
ollama pull gpt-oss:20b
ollama list
echo "Ollama self-hosted inference ready on http://127.0.0.1:11434 (loopback only)."
