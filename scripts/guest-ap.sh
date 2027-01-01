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

write_captive_dns() {
  local dir=/etc/NetworkManager/dnsmasq-shared.d
  local file="$dir/pi4agent-captive.conf"
  local gateway="${GUEST_GATEWAY:-10.42.0.1}"
  if [ -n "$SUDO" ]; then
    $SUDO mkdir -p "$dir"
    printf '# Pi4Agent captive portal: resolve all names to the AP gateway\naddress=/#/%s\n' \
      "$gateway" | $SUDO tee "$file" >/dev/null
  else
    mkdir -p "$dir"
    printf '# Pi4Agent captive portal: resolve all names to the AP gateway\naddress=/#/%s\n' \
      "$gateway" >"$file"
  fi
  echo "Wrote captive DNS config: $file"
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
  captive)
    write_captive_dns
    run_nmcli connection down "$CONN" 2>/dev/null || true
    sleep 1
    run_nmcli connection up "$CONN"
    echo "Captive portal DNS active (wildcard -> ${GUEST_GATEWAY:-10.42.0.1})"
    ;;
  recreate)
    write_captive_dns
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
    echo "Usage: sudo $0 status|up|down|recreate|captive" >&2
    exit 2
    ;;
esac
