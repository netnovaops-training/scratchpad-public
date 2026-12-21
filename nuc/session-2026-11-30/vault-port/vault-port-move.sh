#!/bin/bash
# vault-port-move.sh - safely move the vault USB SSD (/mnt/vault) to a faster USB port on the NUC (2026-12-01).
# Ticket P2-OPS-vault-ssd-runs-usb2-speed: lsusb -t showed the enclosure at 480M (USB 2, ~40 MB/s).
# Run as: sudo /home/user/bin/vault-port-move.sh
# Steps: stop the 4 containers that use the vault -> unmount everything under /mnt/vault -> YOU move the cable ->
# wait for the disk (same UUID, fstab mounts it) -> mount -> start the containers -> print the new USB speed.
# If anything fails before the unplug prompt, it starts the containers again and stops. Changes no data.
# OUTCOME: see the session README, "Vault USB port".
set -uo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
UUID=45b66553-e976-4f9c-8bc9-8a1ea0d6f691
CONTAINERS="find nuc-homelab-abyss-1 nuc-homelab-abyss-mounts-1 kavita"

speed() {
  # USB speed of the bus device holding the vault disk, e.g. 480 / 5000 / 10000
  local dev; dev=$(readlink -f "/dev/disk/by-uuid/$UUID" 2>/dev/null) || return 1
  local sys; sys=$(readlink -f "/sys/class/block/$(basename "$dev")")
  while [ "$sys" != / ]; do
    [ -f "$sys/speed" ] && [ -f "$sys/idVendor" ] && { cat "$sys/speed"; return 0; }
    sys=$(dirname "$sys")
  done
  return 1
}

start_back() { docker start $CONTAINERS >/dev/null 2>&1; echo "containers started again"; }

echo "now: vault at $(speed || echo '?') Mb/s"
echo "stopping: $CONTAINERS"
docker stop -t 30 $CONTAINERS >/dev/null || { start_back; exit 1; }
sync
if ! umount -R /mnt/vault; then
  echo "unmount failed; what holds it:"; fuser -vm /mnt/vault 2>&1 | head -20
  mount /mnt/vault 2>/dev/null; start_back; exit 1
fi
echo
echo ">>> The vault is unmounted. Move its cable to a blue USB-A or USB-C port now."
echo ">>> Then press Enter."
read -r _
for i in $(seq 1 30); do [ -e "/dev/disk/by-uuid/$UUID" ] && break; sleep 2; done
[ -e "/dev/disk/by-uuid/$UUID" ] || { echo "disk not seen after 60 s: plug it back in and run: sudo mount /mnt/vault"; exit 1; }
mount /mnt/vault || { echo "mount failed"; exit 1; }
start_back
s=$(speed || echo '?')
echo "vault mounted: $(findmnt -no SOURCE /mnt/vault), USB speed $s Mb/s"
case "$s" in
  5000|10000|20000) echo "OK: fast port." ;;
  *) echo "Still slow ($s). Try another port (run this again) or a USB 3 cable." ;;
esac
