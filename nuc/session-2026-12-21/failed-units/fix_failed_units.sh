#!/bin/bash
# fix_failed_units.sh (2026-12-22) - clears the two failed units on the NUC. Run: sudo bash ~/nuc-homelab/bin/fix_failed_units.sh
#
# 1. mnt-music.mount: /etc/fstab line 16 mounts 192.168.1.68:/volume1/Music over NFS. The NAS NFS port (2049) now
#    refuses connections and nothing on the NUC uses /mnt/music (music reaches Abyss, the relay and Jellyfin over SMB
#    3.1.1: /mnt/vault/abyss-mounts/nas/music, nas_music_relay). The Pi retired its NFS /mnt/music the same way.
#    Fix: comment the line out (kept, with a note), stop the automount, clear the failed state.
# 2. systemd-networkd-wait-online: netplan makes it wait for enp2s0 (no cable) as well as eno1 (the one in use),
#    so it times out at every boot (about 2 min). Fix: mark enp2s0 optional in netplan (`netplan set`), regenerate.
#    No `netplan apply`: the running network is not touched.
# Backups: /root/fix-failed-units-2026-12-22/ (fstab + netplan). Undo: printed at the end.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }
B=/root/fix-failed-units-2026-12-22
mkdir -p "$B"
cp -a /etc/fstab "$B/fstab"
cp -a /etc/netplan "$B/netplan"
echo "backups in $B"

# ---- 1. music NFS line
LINE='192.168.1.68:/volume1/Music /mnt/music nfs4'
if grep -q "^$LINE" /etc/fstab; then
  python3 - <<'PY'
p = "/etc/fstab"
s = open(p).read().split("\n")
out = []
for ln in s:
    if ln.startswith("192.168.1.68:/volume1/Music /mnt/music nfs4"):
        out.append("# 2026-12-22 retired: NAS NFS is closed and nothing uses /mnt/music (music comes over SMB). Was:")
        out.append("# " + ln)
    else:
        out.append(ln)
with open(p, "r+") as f:          # in place: same inode
    f.seek(0); f.write("\n".join(out)); f.truncate()
PY
  echo "fstab: music NFS line commented out"
else
  echo "fstab: music NFS line not active (nothing to do)"
fi
systemctl daemon-reload
systemctl stop mnt-music.automount 2>/dev/null || true
systemctl reset-failed mnt-music.mount 2>/dev/null || true
findmnt -n /mnt/music >/dev/null && umount -l /mnt/music || true

# ---- 2. networkd waits only for eno1
netplan set ethernets.enp2s0.optional=true
netplan generate
systemctl daemon-reload
echo "wait-online now waits for:"
systemctl cat systemd-networkd-wait-online.service | grep -E '^ExecStart=.+' | tail -2
systemctl reset-failed systemd-networkd-wait-online.service || true
if systemctl restart systemd-networkd-wait-online.service; then echo "wait-online: OK"; else echo "wait-online: STILL FAILS"; fi

echo
echo "failed units now:"; systemctl --failed --no-legend --plain || true
echo
echo "Undo: cp -a $B/fstab /etc/fstab; cp -a $B/netplan/. /etc/netplan/; netplan generate; systemctl daemon-reload"
