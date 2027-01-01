#!/usr/bin/env bash
# Launch Mote on boot/login on a non-HDMI display (e.g. the 3.5" screen).
# On HDMI, Mote is handled by the idle screensaver helper instead.
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"

export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
if [ -z "${WAYLAND_DISPLAY:-}" ]; then
  for sock in "$XDG_RUNTIME_DIR"/wayland-*; do
    if [ -S "$sock" ]; then
      export WAYLAND_DISPLAY="$(basename "$sock")"
      break
    fi
  done
fi

if [ -z "${WAYLAND_DISPLAY:-}" ]; then
  exit 0
fi

# Only auto-start the persistent Mote window when a non-HDMI output is enabled.
if command -v wlr-randr >/dev/null 2>&1; then
  if ! wlr-randr --json 2>/dev/null | python3 -c '
import json, sys
try:
    outputs = json.load(sys.stdin)
except Exception:
    sys.exit(1)
ok = any(o.get("enabled") and not str(o.get("name", "")).startswith("HDMI-") for o in outputs)
sys.exit(0 if ok else 1)
'; then
    exit 0
  fi
fi

exec "$ROOT/mote" --wait 90
