#!/usr/bin/env bash
# Verify SHA-256 checksum and restore backed-up Ollama models offline for server migration.
set -euo pipefail

ARCHIVE="${1:?Usage: restore-model.sh <archive.tar.zst|tar.gz> [target_ollama_models_dir]}"
TARGET_DIR="${2:-${OLLAMA_MODELS:-$HOME/.ollama/models}}"

if [ -f "${ARCHIVE}.sha256" ]; then
  echo "Verifying SHA-256 checksum..."
  sha256sum -c "${ARCHIVE}.sha256"
fi

mkdir -p "$TARGET_DIR"
echo "Extracting $ARCHIVE -> $TARGET_DIR ..."
if [[ "$ARCHIVE" == *.zst ]]; then
  tar -I zstd -xf "$ARCHIVE" -C "$TARGET_DIR"
else
  tar -xzf "$ARCHIVE" -C "$TARGET_DIR"
fi

echo "Restore complete. Verify offline with: ollama list"
