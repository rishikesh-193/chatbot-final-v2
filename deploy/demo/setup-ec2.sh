#!/usr/bin/env bash
# Setup script for independent Personal AWS EC2 Backend (Ubuntu 22.04/24.04)
# Usage: sudo bash deploy/demo/setup-ec2.sh
set -euo pipefail

REPO_DIR="/home/ubuntu/chatbot-final-v2"
VENV_DIR="/home/ubuntu/chatbot-v2-venv"
DATA_DIR="/home/ubuntu/chatbot-v2-data"
ENV_FILE="/home/ubuntu/chatbot-v2.env"

echo "[1/5] Installing system dependencies..."
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
  build-essential python3 python3-venv python3-dev nginx certbot python3-certbot-nginx

echo "[2/5] Creating Python virtual environment and installing CPU-only PyTorch..."
sudo -u ubuntu -H python3 -m venv "$VENV_DIR"
sudo -u ubuntu -H "$VENV_DIR/bin/pip" install --quiet --upgrade pip
sudo -u ubuntu -H nice -n 15 "$VENV_DIR/bin/pip" install --no-cache-dir --quiet \
  torch --index-url https://download.pytorch.org/whl/cpu

echo "[3/5] Installing Linux-compatible backend dependencies..."
sudo -u ubuntu -H nice -n 15 "$VENV_DIR/bin/pip" install --no-cache-dir --quiet \
  -r "$REPO_DIR/deploy/demo/requirements-ec2-linux.txt"

echo "[4/5] Preparing persistent ChromaDB directory and env template..."
sudo -u ubuntu -H mkdir -p "$DATA_DIR/chroma_db"
if [ ! -f "$ENV_FILE" ]; then
  cat > "$ENV_FILE" <<'EOF'
GROQ_API_KEY=replace_with_your_groq_api_key
CORS_ORIGINS=https://YOUR_VERCEL_APP.vercel.app
LIVE_WEB_TRUSTED_HOSTS=mlrit.ac.in,www.mlrit.ac.in,files.mlrit.ac.in
EOF
  chown ubuntu:ubuntu "$ENV_FILE"
  chmod 600 "$ENV_FILE"
  echo "Created $ENV_FILE — populate GROQ_API_KEY and CORS_ORIGINS before starting service."
fi

echo "[5/5] Installing systemd unit..."
install -m 644 "$REPO_DIR/deploy/demo/mlrit-chatbot-v2.service" /etc/systemd/system/mlrit-chatbot-v2.service
systemctl daemon-reload
systemctl enable mlrit-chatbot-v2

echo "Setup complete. Edit $ENV_FILE, configure Nginx from deploy/demo/nginx-chatbot-v2.conf, then run:"
echo "  sudo systemctl start mlrit-chatbot-v2 && curl -fsS http://127.0.0.1:8001/health"
