#!/usr/bin/env bash
# Enable/disable the optional 3.5" SPI HAT in the Raspberry Pi boot config.
# Usage: sudo pi4agent-hat on|off|status
set -euo pipefail

CONFIG="${PI4AGENT_BOOT_CONFIG:-/boot/firmware/config.txt}"
ACTION="${1:-status}"

if [ "$(id -u)" -ne 0 ]; then
  echo "hat: must run as root. Try: sudo $0 $ACTION" >&2
  exit 1
fi

case "$ACTION" in
  on|off|status) ;;
  *)
    echo "Usage: sudo $0 on|off|status" >&2
    exit 2
    ;;
esac

python3 - "$ACTION" "$CONFIG" <<'PY'
import os
import shutil
import sys
from pathlib import Path

action, config_path = sys.argv[1], sys.argv[2]
path = Path(config_path)
if not path.is_file():
    print(f"hat: config not found: {path}", file=sys.stderr)
    raise SystemExit(1)

lines = path.read_text(encoding="utf-8").splitlines()

def strip_hat(lines):
    out = []
    in_block = False
    for line in lines:
        s = line.strip()
        if s == "# BEGIN pi4agent-hat":
            in_block = True
            continue
        if s == "# END pi4agent-hat":
            in_block = False
            continue
        if in_block:
            continue
        if s in (
            "# Pi4Agent 3.5in SPI LCD (ILI9486 + XPT2046 touch)",
            "dtparam=spi=on",
            "dtoverlay=piscreen,drm",
        ):
            continue
        out.append(line)
    return out

enabled = any(
    line.strip() == "dtoverlay=piscreen,drm" for line in lines
)

if action == "status":
    print("3.5\" HAT config:", "enabled" if enabled else "disabled")
    print("config file:", path)
    raise SystemExit(0)

backup = path.with_name(path.name + ".pi4agent-bak")

if action == "off":
    if not enabled:
        print("3.5\" HAT already disabled")
        raise SystemExit(0)
    shutil.copy2(path, backup)
    new_lines = strip_hat(lines)
    path.write_text("\n".join(new_lines).rstrip("\n") + "\n", encoding="utf-8")
    os.sync()
    print(f"3.5\" HAT disabled in {path} (backup: {backup})")
    print("Reboot required. After reboot only HDMI will be present.")
elif action == "on":
    if enabled:
        print("3.5\" HAT already enabled")
        raise SystemExit(0)
    shutil.copy2(path, backup)
    new_lines = strip_hat(lines)
    while new_lines and new_lines[-1].strip() == "":
        new_lines.pop()
    new_lines.extend(
        [
            "",
            "# BEGIN pi4agent-hat",
            "dtparam=spi=on",
            "dtoverlay=piscreen,drm",
            "# END pi4agent-hat",
        ]
    )
    path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    os.sync()
    print(f"3.5\" HAT enabled in {path} (backup: {backup})")
    print("Reboot required to load the SPI display overlay.")
PY
