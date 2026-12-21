#!/usr/bin/env bash
# pat-ps3-pair.sh (2026-12-03, Jason: "She has PS3 controllers already, aftermarket").
# PS3 pads (real DualShock 3 and clones like SHANWAN / Gasia / PANHAI) pair by USB cable, not by "scan":
# plugged into the Pi, BlueZ's sixaxis plugin writes the Pi's address into the pad; after that the PS button
# connects it wirelessly. DS3s do not "bond", so BlueZ must allow unbonded input (ClassicBondedOnly=false).
# RetroArch button maps for these pads were installed 12-03 in ~/.config/retroarch/autoconfig/udev (441 profiles).
#   sudo bash pat-ps3-pair.sh       then follow the prompts, one controller at a time
# Status: written 2026-12-03, NOT yet run. Re-runnable.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo: sudo bash $0"; exit 1; }

echo "== 1/2 Let PS3 controllers connect (BlueZ input.conf)"
CONF=/etc/bluetooth/input.conf
if ! grep -q '^ClassicBondedOnly=false' "$CONF"; then
  cp -n "$CONF" "$CONF.bak-ps3-20261203"
  sed -i 's/^#\?ClassicBondedOnly=.*/ClassicBondedOnly=false/' "$CONF"
  systemctl restart bluetooth; sleep 2
fi
grep '^ClassicBondedOnly' "$CONF"
rfkill unblock bluetooth || true
bluetoothctl power on >/dev/null

echo "== 2/2 Pair controllers"
while true; do
  read -rp "Plug ONE PS3 controller into the Pi with its USB cable, wait 5 s, then press Enter (or type q): " a
  [ "$a" = q ] && break
  sleep 3
  # The sixaxis plugin registers the pad as a device; trust every Sony/PS3-looking one so it may reconnect.
  found=0
  while read -r _ mac name; do
    if echo "$name" | grep -qiE 'playstation|ps3|sony|shanwan|gasia|panhai|gamepad|controller'; then
      bluetoothctl trust "$mac" >/dev/null && echo "  trusted: $name ($mac)"; found=1
    fi
  done < <(bluetoothctl devices)
  if [ "$found" = 0 ]; then
    echo "  Not seen over Bluetooth. It still works on the USB cable. Some cheap clones only work wired."
  else
    echo "  Unplug it and press the PS button: lights stop flashing = connected."
  fi
done
echo "Done. In the game menu, if buttons are wrong: Settings > Input > Port 1 Controls > Set All Controls."
