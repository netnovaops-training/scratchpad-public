#!/bin/bash
# 287 P2-NET-certificate-expiry-warnings-off-4-5 (2026-12-09). Turns on "certificate expiry notification" for every
# HTTPS monitor in the NUC's Uptime Kuma. Kuma keeps monitors in memory, so: stop it, back up kuma.db, update the
# copy, put it back, start. Backup: ~/backups/kuma.db.bak-certexpiry-20261209 (restore = same steps in reverse).
set -euo pipefail
K=nuc-homelab-uptime-kuma-1
W=$(mktemp -d /tmp/kuma.XXXX)
docker stop "$K" >/dev/null
docker cp -q "$K:/app/data/kuma.db" "$W/kuma.db"
mkdir -p ~/backups && cp "$W/kuma.db" ~/backups/kuma.db.bak-certexpiry-20261209
python3 - "$W/kuma.db" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
q = "select id, name, active, expiry_notification from monitor where url like 'https://%'"
before = c.execute(q).fetchall()
n = c.execute("update monitor set expiry_notification = 1 where url like 'https://%' and coalesce(expiry_notification,0) = 0").rowcount
c.commit()
print("HTTPS monitors:", len(before), " switched on:", n)
for r in c.execute(q): print("  ", r)
PY
docker cp -q "$W/kuma.db" "$K:/app/data/kuma.db"
docker start "$K" >/dev/null
rm -f "$W/kuma.db"; rmdir "$W"
sleep 15
echo "kuma: $(docker inspect -f '{{.State.Status}}' $K), http $(curl -s -o /dev/null -w %{http_code} http://127.0.0.1:3001/)"
