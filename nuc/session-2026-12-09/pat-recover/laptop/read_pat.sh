#!/bin/sh
# Mount pat's SD (sde2 'writable') READ-ONLY in laptop WSL and read the last boots. 2026-12-10.
set -u
M=/mnt/deecard; mkdir -p $M
mountpoint -q $M || mount -o ro,noload /dev/sde2 $M || exit 1
echo "== os"; grep PRETTY $M/etc/os-release
echo "== hostname"; cat $M/etc/hostname
echo "== users"; awk -F: '$3>=1000 && $3<60000 {print $1}' $M/etc/passwd
echo "== kernels"; ls $M/boot | grep -E "vmlinuz|initrd" ; ls $M/usr/lib/modules
echo "== netplan files"; ls -l $M/etc/netplan/
echo "== tailscale installed?"; ls $M/usr/sbin/tailscaled 2>&1 | tail -1
echo "== boots"; journalctl -D $M/var/log/journal --list-boots --no-pager 2>&1 | tail -8
echo "== last boot: warnings/errors"
journalctl -D $M/var/log/journal -b -0 -p warning --no-pager -o short-monotonic 2>&1 | grep -viE "psk|passphrase|password" | tail -40
echo "== last boot: tail"
journalctl -D $M/var/log/journal -b -0 --no-pager -o short-monotonic 2>&1 | grep -viE "psk|passphrase|password" | tail -25
echo "== power/fs/brcmf whole journal"
journalctl -D $M/var/log/journal --no-pager 2>&1 | grep -iE "under-voltage|undervolt|EXT4-fs error|I/O error|brcmf.*-110|Kernel panic|oops" | tail -15
