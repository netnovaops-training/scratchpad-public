#!/usr/bin/env bash
# add-wifi.sh (2026-12-03, Jason: "pat" joins Mom's Wi-Fi later). Run on the Pi: sudo bash add-wifi.sh
# Asks for the Wi-Fi name and password (password hidden), writes /etc/netplan/60-wifi.yaml (root-only, 600)
# and applies it. The cable connection is left as is, so if the Wi-Fi details are wrong you do not lose the Pi.
# Status: written 2026-12-03, NOT yet run on the real Pi.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo: sudo bash $0"; exit 1; }
WIF="$(ls /sys/class/net | grep -m1 '^wl' || true)"
[ -n "$WIF" ] || { echo "No Wi-Fi adapter found."; exit 1; }
read -rp  "Wi-Fi name (SSID, exactly as on the Spectrum sticker): " SSID
read -rsp "Wi-Fi password (hidden): " PSK; echo
f=/etc/netplan/60-wifi.yaml
umask 077
cat > "$f" <<YAML
network:
  version: 2
  wifis:
    $WIF:
      dhcp4: true
      optional: true
      access-points:
        "$SSID":
          password: "$PSK"
YAML
unset PSK
chmod 600 "$f"
netplan generate && netplan apply
echo "Waiting for Wi-Fi..."; for i in $(seq 1 20); do ip -4 -br addr show "$WIF" | grep -q 'UP.*[0-9]\.' && break; sleep 2; done
ip -4 -br addr show "$WIF"
echo "If an address shows above, Wi-Fi works: the cable can be unplugged."
