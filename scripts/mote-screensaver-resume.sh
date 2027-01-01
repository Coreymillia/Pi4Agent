#!/usr/bin/env bash
# swayidle resume handler for the HDMI Mote screensaver.
#
# Launching the screensaver moves the virtual pointer to the HDMI output so
# labwc places the window there; that virtual movement can immediately trigger
# swayidle's resume event. Ignore resume events for a few seconds after launch
# so the screensaver stays up, while normal input after that closes it.
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/pi4agent-mote"
GUARD="$STATE_DIR/screensaver-launch-guard"

if [ -f "$GUARD" ]; then
  launched="$(cat "$GUARD" 2>/dev/null || echo 0)"
  now="$(date +%s)"
  if [ $((now - launched)) -lt 5 ]; then
    exit 0
  fi
fi

exec "$ROOT/mote" --close-screensaver
