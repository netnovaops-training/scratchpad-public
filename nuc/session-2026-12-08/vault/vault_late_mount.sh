#!/bin/bash
# vault_late_mount.sh (2026-12-08, P1-BAK-vault-unmounted-after-reboot-20261203). Run ONCE as root on the NUC:
#   sudo bash ~/vault_late_mount.sh
# Problem (12-03 boot): the USB disk attached 23 min late. nofail let the boot go on (good), but
#   1) nothing ever retried the mount when the disk did arrive, and
#   2) vault-containers.path failed with "Dependency failed" (a path unit requires the mount it watches),
#      so even a hand mount brought nothing back. Jason restarted the containers by hand on 12-06.
# Fix:
#   1) udev rule: when the disk with the vault UUID appears (at boot or late), systemd starts mnt-vault.mount.
#   2) mnt-vault.mount wants vault-containers.service (after the mount), so containers start whenever it mounts.
#      BindsTo: the service goes inactive if the vault unmounts, so the next mount runs it again.
#   3) vault-containers.path disabled (replaced by 2; it watched the retired immich/ folder).
#   vault-shield.service is unchanged: it still stops the containers at boot when the vault is missing.
# Self-test (no reboot): stop the containers, unmount, replay the disk's "add" event, expect mount + containers.
# find, kavita, abyss, abyss-mounts are down for about a minute. On any failure: mount by hand + guard up.
set -u
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
UUID=45b66553-e976-4f9c-8bc9-8a1ea0d6f691
GUARD=/home/user/nuc-homelab/vault-guard.sh
RULE=/etc/udev/rules.d/99-vault-mount.rules
DROP=/etc/systemd/system/vault-containers.service.d/after-mount.conf
asserver() { runuser -u server -- "$@"; }
recover() { echo "!! $1 -- recovering"; systemctl start mnt-vault.mount; asserver "$GUARD" up; findmnt /mnt/vault; exit 1; }

echo "== 1/4 install"
cat > "$RULE" <<EOF
# 2026-12-08 P1-BAK-vault-unmounted-after-reboot-20261203: mount the vault whenever its disk appears, even late.
ACTION=="add", SUBSYSTEM=="block", ENV{ID_FS_UUID}=="$UUID", TAG+="systemd", ENV{SYSTEMD_WANTS}+="mnt-vault.mount"
EOF
mkdir -p "$(dirname "$DROP")"
cat > "$DROP" <<'EOF'
# 2026-12-08 P1-BAK-vault-unmounted-after-reboot-20261203: start the vault containers whenever the vault mounts
# (boot or late disk). Replaces vault-containers.path, which failed with the mount and never retried.
[Unit]
After=mnt-vault.mount
BindsTo=mnt-vault.mount
EOF
mkdir -p /etc/systemd/system/mnt-vault.mount.wants
ln -sf /etc/systemd/system/vault-containers.service /etc/systemd/system/mnt-vault.mount.wants/vault-containers.service
systemctl disable --now vault-containers.path
udevadm control --reload
systemctl daemon-reload
echo "   rule, drop-in, wants link in place; path unit $(systemctl is-enabled vault-containers.path)"

echo "== 2/4 take the vault down (like a missing disk)"
asserver "$GUARD" down
systemctl stop vault-containers.service
systemctl stop mnt-vault.mount || recover "could not unmount (busy?)"
mountpoint -q /mnt/vault && recover "still mounted"
echo "   unmounted"

echo "== 3/4 replay the disk arriving"
DEVN=$(readlink -f /dev/disk/by-uuid/$UUID)
udevadm trigger --action=add "$DEVN"
for i in $(seq 1 30); do mountpoint -q /mnt/vault && break; sleep 1; done
mountpoint -q /mnt/vault || recover "disk add did not mount the vault within 30 s"
echo "   mounted after ${i}s: $(findmnt -n -o SOURCE,UUID /mnt/vault)"
for i in $(seq 1 60); do [ "$(systemctl is-active vault-containers.service)" = active ] && break; sleep 1; done

echo "== 4/4 containers"
bad=0
for c in find kavita nuc-homelab-abyss-1 nuc-homelab-abyss-mounts-1; do
  st=$(docker inspect -f '{{.State.Status}}' "$c" 2>/dev/null || echo absent); echo "   $c $st"
  [ "$st" = running ] || bad=1
done
[ $bad = 0 ] || recover "a container did not come back"
journalctl -u vault-containers.service --since "-3 min" --no-pager -o cat | tail -6
echo "PASS: a late disk now mounts itself and brings its containers back."
