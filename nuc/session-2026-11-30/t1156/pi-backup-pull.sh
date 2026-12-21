#!/usr/bin/env bash
# pi-backup-pull.sh - copy the Pi 5 ("alex") home folder and its small docker volumes onto the NUC every night,
# so the NUC's own Kopia snapshot (bin/kopia-nuc.sh, 01:30) carries them to the NAS. Written 2026-11-15 after the
# home wipe showed the Pi had no backup at all (kopia was never installed there; kopia_setup.sh needs a NAS key).
#
# Why pull from the NUC instead of running kopia on the Pi: the Pi is on an SD card (memory: no SD-heavy writes).
# rsync only reads changed files there and writes nothing on the Pi. The NUC already has a working key to the Pi
# (server@nuc-20261115, tested 11-15) and the Pi has passwordless sudo, used here only to read docker volumes.
#
# Skipped on purpose: alex_nas_music (344 GB, it is the NAS share itself), secrets-cargo-* (Rust build caches,
# rebuildable), Rust target/ folders. Copies are mirrors with --delete INSIDE ~/pi-backup only; deleted Pi files
# stay recoverable from the older Kopia snapshots.
#
#   cron: 0 1 * * * /home/user/bin/pi-backup-pull.sh >> /home/user/pi-backup-pull.log 2>&1
set -uo pipefail
PI="jason@100.64.0.11"   # T1153 (2026-12-01): Pi closed to the LAN; Tailscale only
SSH="ssh -p 1143 -o BatchMode=yes -o ConnectTimeout=15"
DEST="$HOME/pi-backup"
mkdir -p "$DEST/home" "$DEST/volumes"
stamp() { date '+[%F %T]'; }
ok=1

echo "$(stamp) pi home"
rsync -a --delete -e "$SSH" --exclude 'target/' --exclude '.cache/' --exclude 'node_modules/' \
  "$PI:/home/user/" "$DEST/home/" || ok=0

echo "$(stamp) pi docker volumes"
rsync -a --delete -e "$SSH" --rsync-path="sudo -n rsync" \
  --exclude '/alex_nas_music/' --exclude '/secrets-cargo-registry/' --exclude '/secrets-cargo-target/' \
  "$PI:/var/lib/docker/volumes/" "$DEST/volumes/" || ok=0

# the crontab too, so a lost crontab can be put back
$SSH "$PI" 'crontab -l' > "$DEST/crontab.txt" 2>/dev/null || ok=0

if [ "$ok" = 1 ]; then echo "$(stamp) pi backup done ($(du -sh "$DEST" | cut -f1))"; else echo "$(stamp) pi backup FAILED (see above)"; exit 1; fi
