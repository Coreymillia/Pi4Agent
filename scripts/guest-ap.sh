#!/usr/bin/env bash
# Manage the MOTEGuestWiFi open AP on wlan1 (Alfa AWUS036ACM / MT7612U).
# Usage: sudo pi4agent-ap status|up|down|recreate
set -euo pipefail

CONN="${GUEST_AP_CONNECTION:-MOTEGuestWiFi}"
SSID="${GUEST_AP_SSID:-MOTEGuestWiFi}"
IFACE="${GUEST_AP_IFACE:-wlan1}"
ACTION="${1:-status}"

strip_sudo() { "$@"; }
if [ "$(id -u)" -ne 0 ]; then
  SUDO="sudo"
else
  SUDO=""
fi

run_nmcli() {
  if [ -n "$SUDO" ]; then
    $SUDO nmcli "$@"
  else
    nmcli "$@"
  fi
}

case "$ACTION" in
  status)
    echo "--- connection ---"
    nmcli -f GENERAL.STATE,GENERAL.CONNECTION,IP4.ADDRESS device show "$IFACE" 2>&1 | head -10 || true
    echo "--- wireless ---"
    /usr/sbin/iw dev "$IFACE" info 2>&1 | grep -E "ssid|type|channel|addr" || true
    echo "--- address ---"
    ip -br addr show "$IFACE" 2>&1 || true
    ;;
  down)
    run_nmcli connection down "$CONN" 2>&1 || true
    echo "AP down (MOTEGuestWiFi connection no longer active)"
    ;;
  up)
    run_nmcli connection up "$CONN" 2>&1
    ;;
  recreate)
    root=()
    [ -n "$SUDO" ] && root=($SUDO)
    "${root[@]}" nmcli connection delete "$CONN" 2>/dev/null || true
    "${root[@]}" nmcli connection add type wifi ifname "$IFACE" con-name "$CONN" autoconnect yes ssid "$SSID"
    "${root[@]}" nmcli connection modify "$CONN" \
      802-11-wireless.mode ap 802-11-wireless.band bg 802-11-wireless.channel 6 \
      ipv4.method shared ipv6.method disabled connection.autoconnect yes \
      connection.autoconnect-priority 100
    "${root[@]}" nmcli connection up "$CONN"
    ;;
  *)
    echo "Usage: sudo $0 status|up|down|recreate" >&2
    exit 2
    ;;
esac
