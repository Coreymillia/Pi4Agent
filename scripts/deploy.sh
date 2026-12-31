#!/usr/bin/env bash
# Deploy this repo to the Raspberry Pi without copying large models or build dirs.
#
# Usage:
#   PI_HOST=coreymillia@10.160.0.130 ./scripts/deploy.sh
# (SSH key auth recommended; you can also set up an ssh config alias.)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PI_HOST="${PI_HOST:-coreymillia@10.160.0.130}"
PI_DIR="${PI_DIR:-/home/coreymillia/Pi4Agent}"

echo "Deploying $ROOT -> $PI_HOST:$PI_DIR"

ssh "$PI_HOST" "mkdir -p '$PI_DIR'"

if ssh "$PI_HOST" "command -v rsync >/dev/null 2>&1"; then
  rsync -az --delete \
    --exclude '.git' \
    --exclude 'logs' \
    --exclude 'data' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude 'models' \
    --exclude '*.gguf' \
    --exclude '*.part' \
    --exclude 'llama.cpp' \
    "$ROOT/" "$PI_HOST:$PI_DIR/"
else
  echo "rsync not found on Pi; falling back to tar over ssh"
  tar -C "$ROOT" -czf - \
    --exclude '.git' \
    --exclude 'logs' \
    --exclude 'data' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude 'models' \
    --exclude '*.gguf' \
    --exclude '*.part' \
    --exclude 'llama.cpp' \
    . | ssh "$PI_HOST" "tar -C '$PI_DIR' -xzf -"
fi

ssh "$PI_HOST" "chmod +x '$PI_DIR/scripts/download-models.py' '$PI_DIR/scripts/start-webui.sh' '$PI_DIR/scripts/deploy.sh' && sync"

echo "Done. On the Pi run: cd $PI_DIR && ./scripts/start-webui.sh"
