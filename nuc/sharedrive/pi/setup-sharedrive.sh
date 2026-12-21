#!/bin/bash
# setup-sharedrive.sh (2026-11-24): turn the old pfSense installer USB on the Pi 5 into SHAREDRIVE.
# Run ON THE PI as:  sudo bash setup-sharedrive.sh <dir with the pi/ files> <publish public key file>
#
# The ONLY destructive step is the wipe of /dev/sdb, and it runs only when ALL of these hold:
#   - /dev/sdb is USB (TRAN=usb), exactly 123731968000 bytes (115.2G), serial 24071688010142,
#     /dev/disk/by-id/usb-ASolid_USB_24071688010142-0:0 points at it,
#   - it carries the old pfSense partitions (labels EFISYS and PFSENSE),
#   - nothing on it is mounted and the root filesystem is NOT on it (root is mmcblk0),
#   - the two backups exist (checked by the caller on both machines; this re-checks the Pi copy's sha256).
# A re-run after the wipe sees label SHAREDRIVE and skips the wipe.
# Backups of every file changed go to /home/user/archive/2026-11-24/sharedrive/.
set -euo pipefail
SRC=${1:?pi files dir}; PUB=${2:?publish public key file}
DEV=/dev/sdb
BYID=/dev/disk/by-id/usb-ASolid_USB_24071688010142-0:0
WANT_BYTES=123731968000
WANT_SERIAL=24071688010142
IMG=/home/user/usb-backup-2026-11-24/usb-first-1280MB.img.gz
IMG_SHA=2a9d6f34585e33bd9815aadc56271cf4651bba095f4343fab1975fa111aa85bf
BK=/home/user/archive/2026-11-24/sharedrive
MNT=/srv/sharedrive
FSTAB_LINE="LABEL=SHAREDRIVE $MNT ext4 defaults,noatime,nosuid,nodev,noexec,nofail,x-systemd.device-timeout=10 0 2"

die() { echo "REFUSED: $*" >&2; exit 1; }
say() { echo "== $*"; }

[ "$(id -u)" = 0 ] || die "run with sudo"
mkdir -p "$BK"; chown jason:jason /home/user/archive/2026-11-24 "$BK"

# ---------- 1. verify the device ----------
[ "$(readlink -f "$BYID")" = "$DEV" ] || die "$BYID is not $DEV"
[ "$(lsblk -dno TRAN $DEV)" = usb ] || die "$DEV is not USB"
[ "$(lsblk -bdno SIZE $DEV)" = "$WANT_BYTES" ] || die "$DEV size is not $WANT_BYTES"
[ "$(lsblk -dno SERIAL $DEV)" = "$WANT_SERIAL" ] || die "$DEV serial mismatch"
case "$(findmnt -no SOURCE /)" in /dev/mmcblk0*) ;; *) die "root fs is not on mmcblk0";; esac
lsblk -no PKNAME "$(findmnt -no SOURCE /)" | grep -qx mmcblk0 || die "root parent is not mmcblk0"
if lsblk -no MOUNTPOINT $DEV | grep -q .; then
  if [ "$(lsblk -no MOUNTPOINT ${DEV}1)" != "$MNT" ]; then die "something on $DEV is mounted"; fi
fi
LABELS=$(lsblk -no LABEL $DEV | tr '\n' ' ')
say "device ok: $DEV usb $WANT_BYTES serial $WANT_SERIAL labels: $LABELS"

# ---------- 2. wipe (only if still the pfSense stick) ----------
if echo "$LABELS" | grep -qw SHAREDRIVE; then
  say "already SHAREDRIVE: wipe skipped"
else
  echo "$LABELS" | grep -qw EFISYS && echo "$LABELS" | grep -qw PFSENSE || die "labels are not EFISYS+PFSENSE"
  [ "$(sha256sum "$IMG" | cut -d' ' -f1)" = "$IMG_SHA" ] || die "backup image sha256 mismatch"
  sfdisk -d $DEV > "$BK/sdb-partition-table-before.sfdisk"
  say "WIPING $DEV"
  wipefs -a ${DEV}1 ${DEV}2 ${DEV}3 >/dev/null 2>&1 || true
  wipefs -a $DEV
  parted -s $DEV mklabel gpt mkpart SHAREDRIVE ext4 1MiB 100%
  partprobe $DEV; udevadm settle
  [ -b ${DEV}1 ] || die "${DEV}1 missing after partitioning"
  mkfs.ext4 -q -F -L SHAREDRIVE -m 0 ${DEV}1
  udevadm settle
fi

# ---------- 3. mount by label (fstab, nofail) ----------
mkdir -p $MNT
cp -a /etc/fstab "$BK/fstab.before"
if ! grep -q "^LABEL=SHAREDRIVE " /etc/fstab; then
  printf '\n# 2026-11-24 SHAREDRIVE: the old pfSense USB, read-only file service for the NUC (sharedrive).\n# nofail: a missing USB never stops boot. nosuid,nodev,noexec: data only.\n%s\n' "$FSTAB_LINE" >> /etc/fstab
fi
systemctl daemon-reload
mountpoint -q $MNT || mount $MNT
findmnt -no OPTIONS $MNT | grep -q noexec || die "mount options missing"

# ---------- 4. publish user: rrsync write-only into the drive ----------
id sharepub >/dev/null 2>&1 || useradd --system --create-home --home-dir /var/lib/sharepub --shell /bin/sh sharepub
passwd -l sharepub >/dev/null
chown sharepub:sharepub $MNT; chmod 0755 $MNT
install -d -o sharepub -g sharepub -m 0700 /var/lib/sharepub/.ssh
KEY=$(awk 'NF>=2 && $1=="ssh-ed25519" {print $1" "$2" "$3; exit}' "$PUB")
[ -n "$KEY" ] || die "no ed25519 key in $PUB"
[ -f /var/lib/sharepub/.ssh/authorized_keys ] && cp -a /var/lib/sharepub/.ssh/authorized_keys "$BK/sharepub.authorized_keys.before"
printf 'from="100.64.0.13",restrict,command="/usr/bin/rrsync -wo -munge /srv/sharedrive" %s\n' "$KEY" \
  > /var/lib/sharepub/.ssh/authorized_keys
chown sharepub:sharepub /var/lib/sharepub/.ssh/authorized_keys; chmod 0600 /var/lib/sharepub/.ssh/authorized_keys

# ---------- 5. firewall + Tailscale-only socket ----------
install -d -m 0755 /etc/sharedrive
install -m 0644 "$SRC/fw.nft" /etc/sharedrive/fw.nft
for u in sharedrive-fw.service sharedrive-proxy.socket sharedrive-proxy.service; do
  [ -f /etc/systemd/system/$u ] && cp -a /etc/systemd/system/$u "$BK/$u.before"
  install -m 0644 "$SRC/$u" /etc/systemd/system/$u
done
systemctl daemon-reload
systemctl enable --now sharedrive-fw.service
systemctl restart sharedrive-fw.service
systemctl enable --now sharedrive-proxy.socket

# ---------- 6. the read-only file server ----------
install -d -o jason -g jason /home/user/sharedrive
install -o jason -g jason -m 0644 "$SRC/docker-compose.yml" /home/user/sharedrive/docker-compose.yml
sudo -u jason docker compose -f /home/user/sharedrive/docker-compose.yml up -d
say "done"
