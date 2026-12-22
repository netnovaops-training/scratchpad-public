#!/bin/bash
# nd_backup_to_nas.sh (2026-12-21, music audit: Navidrome had no database backup).
# Navidrome on the Pi makes its own DB backup at 03:30 Eastern into /data/backup (keeps 7, on the Pi's SD card).
# This NUC job (cron 03:50) copies the newest one to the NAS, gzipped: Computer backup/backups/navidrome/,
# checks the copy (sha256 of the unzipped bytes on the NAS == sha256 on the Pi), keeps 30 days there.
# Restore: copy back, gunzip, then on the Pi with Navidrome stopped: navidrome backup restore --backup-file <file>.
# A failure goes to ~/alerts/navidrome-backup.alert (mailed by nuc_alert_mail.py at 05:20).
set -euo pipefail
PI=(ssh -p 850 -o BatchMode=yes -o ConnectTimeout=10 jason@100.64.0.11)
NAS=(ssh -p 850 -i /home/user/.ssh/id_ed25519_nas -o IdentitiesOnly=yes -o LogLevel=ERROR -o BatchMode=yes jay@192.168.1.68)
DEST="/volume1/Computer backup/backups/navidrome"
ALERT=/home/user/alerts/navidrome-backup.alert
say() { echo "$(date '+%F %T') $*"; }
fail() { say "FAILED: $*"; mkdir -p /home/user/alerts; echo "$(date '+%F %T') Navidrome DB backup copy failed: $*" >> "$ALERT"; exit 1; }
trap 'fail "line $LINENO"' ERR

newest=$("${PI[@]}" "docker exec navidrome sh -c 'ls -t /data/backup/navidrome_backup_*.db 2>/dev/null | head -1'")
[ -n "$newest" ] || fail "no backup file on the Pi"
name=$(basename "$newest")
case "$name" in navidrome_backup_*.db) ;; *) fail "unexpected name";; esac
age=$("${PI[@]}" "docker exec navidrome sh -c 'echo \$(( \$(date +%s) - \$(stat -c %Y $newest) ))'")
[ "$age" -lt 172800 ] || fail "newest Pi backup is $((age / 3600)) h old (Navidrome's own backup stopped?)"
if "${NAS[@]}" "test -s \"$DEST/$name.gz\""; then say "already on the NAS: $name"; exit 0; fi
src_sum=$("${PI[@]}" "docker exec navidrome sha256sum $newest" | cut -c1-64)
"${PI[@]}" "docker exec navidrome cat $newest" | gzip -6 | "${NAS[@]}" "mkdir -p \"$DEST\" && cat > \"$DEST/$name.gz.part\""
nas_sum=$("${NAS[@]}" "gzip -dc \"$DEST/$name.gz.part\" | sha256sum" | cut -c1-64)
[ "$src_sum" = "$nas_sum" ] || fail "checksum differs for $name"
"${NAS[@]}" "mv \"$DEST/$name.gz.part\" \"$DEST/$name.gz\" && find \"$DEST\" -maxdepth 1 -name 'navidrome_backup_*.db.gz' -mtime +30 -delete"
size=$("${NAS[@]}" "stat -c %s \"$DEST/$name.gz\"")
say "copied $name to the NAS ($((size / 1048576)) MB gzipped), checksum ok"
