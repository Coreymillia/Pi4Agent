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
  "$ROOT/scripts/mote-screensaver-resume.sh" \
  "$ROOT/scripts/hat.sh" \
  "$ROOT/scripts/guest-ap.sh" \
  "$ROOT/scripts/install-launchers.sh"

# `mote` command in PATH (login shells include ~/.local/bin).
ln -sf "$ROOT/mote" "$HOME_DIR/.local/bin/mote"
ln -sf "$ROOT/scripts/hat.sh" "$HOME_DIR/.local/bin/pi4agent-hat"
ln -sf "$ROOT/scripts/guest-ap.sh" "$HOME_DIR/.local/bin/pi4agent-ap"
if [ -w /usr/local/bin ]; then
  ln -sf "$ROOT/mote" /usr/local/bin/mote
  ln -sf "$ROOT/scripts/hat.sh" /usr/local/bin/pi4agent-hat
  ln -sf "$ROOT/scripts/guest-ap.sh" /usr/local/bin/pi4agent-ap
elif sudo -n true 2>/dev/null; then
  sudo -n ln -sf "$ROOT/mote" /usr/local/bin/mote
  sudo -n ln -sf "$ROOT/scripts/hat.sh" /usr/local/bin/pi4agent-hat
  sudo -n ln -sf "$ROOT/scripts/guest-ap.sh" /usr/local/bin/pi4agent-ap
fi

# Desktop entries (app menu + desktop icon).
DESKTOP_FILE="$HOME_DIR/.local/share/applications/mote.desktop"
cat >"$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Mote
Comment=Open the local Mote presence
Exec=$ROOT/mote --hdmi --wait 10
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

# Launch desktop entries directly without PCManFM's executable-text prompt.
# pcmanfm-pi statically links libfm and reads quick_exec from the user's
# pcmanfm.conf; write it there and in libfm.conf for standard libfm builds.
set_quick_exec() {
  python3 - "$1" "${2:-}" <<'PY'
import sys
from pathlib import Path

p = Path(sys.argv[1])
seed = Path(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] else None
if p.exists():
    text = p.read_text(encoding="utf-8")
elif seed and seed.exists():
    text = seed.read_text(encoding="utf-8")
else:
    text = "[config]\n"
lines = text.splitlines()
hdr = None
for i, line in enumerate(lines):
    if line.strip() == "[config]":
        hdr = i
        break
if hdr is None:
    lines += ["[config]", "quick_exec=1"]
else:
    end = len(lines)
    for j in range(hdr + 1, len(lines)):
        s = lines[j].strip()
        if s.startswith("[") and s.endswith("]"):
            end = j
            break
    for j in range(hdr + 1, end):
        if lines[j].strip().startswith("quick_exec="):
            lines[j] = "quick_exec=1"
            break
    else:
        lines.insert(hdr + 1, "quick_exec=1")
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
}
set_quick_exec "$HOME_DIR/.config/libfm/libfm.conf"
set_quick_exec "$HOME_DIR/.config/pcmanfm/default/pcmanfm.conf" /etc/xdg/pcmanfm/default/pcmanfm.conf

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

# Super+H toggles the HDMI Mote window.
if ! grep -q "pi4agent-mote-keybind-hdmi" "$RC"; then
  python3 - "$RC" "$ROOT/mote --toggle-hdmi" <<'PY'
import sys
from xml.sax.saxutils import quoteattr

path, command = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8").read()
block = (
    "\n    <!-- pi4agent-mote-keybind-hdmi -->\n"
    '    <keybind key="W-h">\n'
    f'      <action name="Execute" command={quoteattr(command)} />\n'
    "    </keybind>\n"
)
idx = text.rfind("  </keyboard>")
if idx == -1:
    raise SystemExit("no </keyboard> in rc.xml")
text = text[:idx] + block + text[idx:]
open(path, "w", encoding="utf-8").write(text)
PY
  echo "Added Super+H HDMI keybind to $RC"
else
  echo "Super+H HDMI keybind already present"
fi

# Touch mapping + cursor placement policy for Mote output targeting.
# (Mote launcher parks the pointer on SPI-1 for the 3.5" screen or HDMI for the
# screensaver; labwc's 'cursor' placement policy then opens the window there.)
if ! grep -q "pi4agent-mote-touch" "$RC" || ! grep -q "<placement>" "$RC" || grep -q "pi4agent-mote-windowrule" "$RC"; then
  python3 - "$RC" <<'PY'
import sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
changed = False

# Remove legacy Mote window rules (MoveToOutput is unreliable on kiosk windows).
while "pi4agent-mote-windowrule" in text:
    start = text.index("    <!-- pi4agent-mote-windowrule -->")
    first = text.index("    </windowRule>", start) + len("    </windowRule>\n")
    second = text.index("    </windowRule>", first) + len("    </windowRule>\n")
    text = text[:start] + text[second:]
    changed = True

if "ADS7846 Touchscreen" not in text:
    idx = text.rfind("</openbox_config>")
    if idx == -1:
        raise SystemExit("no </openbox_config> in rc.xml")
    touch = (
        "  <!-- pi4agent-mote-touch -->\n"
        '  <touch deviceName="ADS7846 Touchscreen" mapToOutput="SPI-1" '
        'mouseEmulation="yes" />\n'
    )
    text = text[:idx] + touch + text[idx:]
    changed = True

if "<placement>" not in text:
    block = "  <placement>\n    <policy>cursor</policy>\n  </placement>\n\n"
    idx = text.find("  <windowRules>")
    if idx == -1:
        idx = text.find("  <snapping>")
    if idx == -1:
        raise SystemExit("no insertion point for placement in rc.xml")
    text = text[:idx] + block + text[idx:]
    changed = True

if changed:
    open(path, "w", encoding="utf-8").write(text)
    print("Updated Mote touch mapping / placement / window rules")
else:
    print("Mote touch mapping / placement already present")
PY
else
  echo "Mote touch mapping / placement already present"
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
echo "  hotkey:    Super+M (toggle 3.5\" Mote), Super+H (toggle HDMI Mote) — reload labwc or re-login"
echo "  desktop:   icon opens Mote on HDMI; quick_exec enabled for PCManFM"
echo "  autostart: persistent Mote on non-HDMI display; HDMI screensaver helper"
echo "  screensaver timeout is configured in Mote settings (default 10 min)"
