#!/usr/bin/env bash
# Backup local Ollama model weights & manifests (no cloud/internet needed on restore).
set -euo pipefail

OLLAMA_DIR="${OLLAMA_MODELS:-$HOME/.ollama/models}"
BACKUP_DIR="${1:-./model-backups}"
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT_ARCHIVE="${BACKUP_DIR}/gpt-oss-20b-ollama-${STAMP}.tar.zst"

mkdir -p "$BACKUP_DIR"
if [ ! -d "$OLLAMA_DIR" ]; then
  echo "ERROR: Ollama models directory not found: $OLLAMA_DIR" >&2
  exit 1
fi

echo "Archiving $OLLAMA_DIR -> $OUT_ARCHIVE ..."
if command -v zstd >/dev/null 2>&1; then
  tar -I zstd -cf "$OUT_ARCHIVE" -C "$OLLAMA_DIR" .
else
  OUT_ARCHIVE="${BACKUP_DIR}/gpt-oss-20b-ollama-${STAMP}.tar.gz"
  tar -czf "$OUT_ARCHIVE" -C "$OLLAMA_DIR" .
fi

sha256sum "$OUT_ARCHIVE" | tee "${OUT_ARCHIVE}.sha256"
echo "Backup complete: $OUT_ARCHIVE"
