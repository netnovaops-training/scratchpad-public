#!/usr/bin/env bash
# nd_restore_check.sh - monthly proof that the newest Navidrome backup on the NAS restores (2026-12-21 music audit).
#
# WHAT: streams the newest navidrome_backup_*.db.gz from the NAS into a RAM-only folder, unzips it, runs
# sqlite "pragma quick_check" and checks that users, playlists and tracks are not empty. Never touches the live
# database on the Pi. Passing run: one log line. Failure: ~/alerts/navidrome-backup.alert (mailed by
# nuc_alert_mail.py), same file nd_backup_to_nas.sh uses.
# TESTED 2026-12-21 by hand: 12-21 backup restored, quick_check ok, playlist 44 / user 2 / media_file 11,624.
set -euo pipefail
ALERT=/home/user/alerts/navidrome-backup.alert
NAS=(ssh -p 850 -i /home/user/.ssh/id_ed25519_nas -o IdentitiesOnly=yes -o LogLevel=ERROR -o ConnectTimeout=20 jay@192.168.1.68)
DEST="/volume1/Computer backup/backups/navidrome"
fail() { echo "$(date '+%F %T') FAIL $*"; echo "$(date '+%F %T') navidrome restore check FAILED: $*" >> "$ALERT"; /bin/rm -rf /dev/shm/nd-restore-check; exit 1; }
trap 'fail "line $LINENO"' ERR
/bin/rm -rf /dev/shm/nd-restore-check
mkdir -m 700 /dev/shm/nd-restore-check
F=$("${NAS[@]}" "ls -1t \"$DEST\"" | grep -E '^navidrome_backup_[0-9._]+\.db\.gz$' | head -1 || true)
[ -n "$F" ] || fail "no backup file on the NAS"
"${NAS[@]}" "cat \"$DEST/$F\"" | gunzip > /dev/shm/nd-restore-check/nd.db
OUT=$(python3 - <<'EOF'
import sqlite3
c = sqlite3.connect("file:/dev/shm/nd-restore-check/nd.db?mode=ro", uri=True)
qc = c.execute("pragma quick_check").fetchone()[0]
n = {t: c.execute(f"select count(*) from {t}").fetchone()[0] for t in ("user", "playlist", "media_file")}
print(qc, n["user"], n["playlist"], n["media_file"])
EOF
)
read -r QC U P M <<< "$OUT"
/bin/rm -rf /dev/shm/nd-restore-check
[ "$QC" = ok ] || fail "$F quick_check=$QC"
[ "$U" -gt 0 ] && [ "$M" -gt 1000 ] || fail "$F looks empty (users $U, tracks $M)"
echo "$(date '+%F %T') OK $F quick_check ok, users $U, playlists $P, tracks $M"
