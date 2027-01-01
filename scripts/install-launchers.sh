#!/usr/bin/env bash
# Install Mote launchers/desktop shortcut/labwc hotkey + autostart entries.
# Run as the desktop user on the Pi (no sudo required; optional sudo link).
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
HOME_DIR="${HOME:?}"

mkdir -p \
  "$HOME_DIR/.local/bin" \
  "$HOME_DIR/.local/share/applications" \
  "$HOME_DIR/Desktop" \
  "$HOME_DIR/.config/labwc" \
  "$ROOT/logs"

chmod +x \
  "$ROOT/mote" \
  "$ROOT/scripts/mote-autostart.sh" \
  "$ROOT/scripts/mote-screensaver.py" \
  "$ROOT/scripts/install-launchers.sh"

# `mote` command in PATH (login shells include ~/.local/bin).
ln -sf "$ROOT/mote" "$HOME_DIR/.local/bin/mote"
if [ -w /usr/local/bin ]; then
  ln -sf "$ROOT/mote" /usr/local/bin/mote
elif sudo -n true 2>/dev/null; then
  sudo -n ln -sf "$ROOT/mote" /usr/local/bin/mote
fi

# Desktop entries (app menu + desktop icon).
DESKTOP_FILE="$HOME_DIR/.local/share/applications/mote.desktop"
cat >"$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Mote
Comment=Open the local Mote presence
Exec=$ROOT/mote --wait 10
Icon=$ROOT/assets/mote.svg
Terminal=false
Categories=Utility;
StartupNotify=false
EOF
cp "$DESKTOP_FILE" "$HOME_DIR/Desktop/Mote.desktop"
chmod +x "$DESKTOP_FILE" "$HOME_DIR/Desktop/Mote.desktop"
if command -v gio >/dev/null 2>&1; then
  gio set "$HOME_DIR/Desktop/Mote.desktop" metadata::trusted true 2>/dev/null || true
fi

# labwc key binding: Super+M toggles Mote.
RC="$HOME_DIR/.config/labwc/rc.xml"
if [ ! -f "$RC" ]; then
  cp /etc/xdg/labwc/rc.xml "$RC"
fi
if ! grep -q "pi4agent-mote-keybind" "$RC"; then
  python3 - "$RC" "$ROOT/mote --toggle" <<'PY'
import sys
from xml.sax.saxutils import quoteattr

path, command = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8").read()
block = (
    "\n    <!-- pi4agent-mote-keybind -->\n"
    '    <keybind key="W-m">\n'
    f'      <action name="Execute" command={quoteattr(command)} />\n'
    "    </keybind>\n"
)
idx = text.rfind("  </keyboard>")
if idx == -1:
    raise SystemExit("no </keyboard> in rc.xml")
text = text[:idx] + block + text[idx:]
open(path, "w", encoding="utf-8").write(text)
PY
  echo "Added Super+M keybind to $RC"
else
  echo "Super+M keybind already present"
fi

# labwc session autostart: persistent Mote on non-HDMI display + HDMI screensaver helper.
AUTOSTART="$HOME_DIR/.config/labwc/autostart"
if [ ! -f "$AUTOSTART" ]; then
  cp /etc/xdg/labwc/autostart "$AUTOSTART"
fi
if ! grep -q "pi4agent-mote-autostart" "$AUTOSTART"; then
  cat >>"$AUTOSTART" <<EOF

# pi4agent-mote-autostart
$ROOT/scripts/mote-autostart.sh >> "$ROOT/logs/mote-autostart.log" 2>&1 &
$ROOT/scripts/mote-screensaver.py >> "$ROOT/logs/screensaver.log" 2>&1 &
EOF
  echo "Added Mote autostart entries to $AUTOSTART"
else
  echo "Mote autostart entries already present"
fi
chmod +x "$AUTOSTART"

echo
echo "Installed:"
echo "  command:   $ROOT/mote (also ~/.local/bin/mote)"
echo "  shortcut:  $DESKTOP_FILE + ~/Desktop/Mote.desktop"
echo "  hotkey:    Super+M (toggle) — reload labwc or re-login to apply"
echo "  autostart: persistent Mote on non-HDMI display; HDMI screensaver helper"
echo "  screensaver timeout is configured in Mote settings (default 10 min)"
