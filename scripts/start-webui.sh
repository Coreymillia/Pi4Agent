#!/usr/bin/env bash
# Start the Pi4Agent chat WebUI server (and its supervised llama-server).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec python3 "$ROOT/app/server.py" "$@"
