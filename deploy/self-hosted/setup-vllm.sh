#!/usr/bin/env bash
# Install vLLM in an isolated Python venv and pre-download openai/gpt-oss-20b.
# Recommended for Linux GPU servers with >=24 GB VRAM (RTX 3090/4090/A10G/L4/A100).
set -euo pipefail

VLLM_VENV="/opt/vllm-venv"
ENV_DIR="/etc/mlrit-chatbot"
ENV_FILE="$ENV_DIR/vllm.env"

echo "[1/4] Creating isolated vLLM virtual environment at $VLLM_VENV..."
sudo python3 -m venv "$VLLM_VENV"
sudo "$VLLM_VENV/bin/pip" install --upgrade pip
sudo "$VLLM_VENV/bin/pip" install vllm huggingface_hub

echo "[2/4] Downloading openai/gpt-oss-20b from Hugging Face..."
sudo "$VLLM_VENV/bin/huggingface-cli" download openai/gpt-oss-20b

echo "[3/4] Preparing vLLM environment template..."
sudo mkdir -p "$ENV_DIR"
if [ ! -f "$ENV_FILE" ]; then
  RAND_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
  echo "VLLM_API_KEY=$RAND_KEY" | sudo tee "$ENV_FILE" >/dev/null
  sudo chmod 600 "$ENV_FILE"
fi

echo "[4/4] Installing systemd unit..."
sudo install -m 644 "$(dirname "$0")/vllm-gpt-oss.service" /etc/systemd/system/vllm-gpt-oss.service
sudo systemctl daemon-reload
echo "Run 'sudo systemctl enable --now vllm-gpt-oss' when ready."
