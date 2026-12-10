#!/usr/bin/env bash
# Install the reboot hold on the NUC (2026-12-09, P2-OPS-nuc-reboot-hold-long-jobs). Run as root:
#   sudo bash /home/user/reboot-hold/install-reboot-hold.sh
# Backs up both root scripts, installs the new ones, makes /run/reboot-hold (owned by server) now and on
# every boot (tmpfiles.d). Prints what it did; changes nothing else.
set -eu
[ "$(id -u)" -eq 0 ] || { echo "run with sudo"; exit 2; }
S=/home/user/reboot-hold
B=/home/user/backups/reboot-hold-20261209
mkdir -p "$B"
cp -p /usr/local/sbin/os_update.sh /usr/local/sbin/nuc-reboot-window "$B/"
bash -n "$S/os_update.sh"; bash -n "$S/nuc-reboot-window"
install -m 0755 -o root -g root "$S/os_update.sh" /usr/local/sbin/os_update.sh
install -m 0755 -o root -g root "$S/nuc-reboot-window" /usr/local/sbin/nuc-reboot-window
echo 'd /run/reboot-hold 0755 server server -' > /etc/tmpfiles.d/reboot-hold.conf
systemd-tmpfiles --create /etc/tmpfiles.d/reboot-hold.conf
ls -ld /run/reboot-hold
echo "installed; backups in $B"
