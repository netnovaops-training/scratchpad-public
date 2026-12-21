#!/usr/bin/env bash
# geoip_update.sh - fetch this month's DB-IP Lite city database for /home's "weather where you are" (v2.2, 2026-11-24).
# DB-IP Lite is CC BY 4.0: the /home footer carries the credit line ("IP geolocation by DB-IP", linked).
# Cron: monthly (DB-IP publishes on the 1st; we fetch on the 3rd). Keeps the previous file as .prev.
# Nothing here is secret; the database holds address ranges, never anyone's visit.
# Steps: download to a temp file in the same folder -> gunzip test -> home_geo.py --check (metadata + a known
# lookup) -> atomic rename. Any failure leaves the current database in place. Literal paths only.
set -euo pipefail
export PATH=/usr/bin:/bin
D=/home/user/nuc-homelab/geoip
L=/home/user/learning-src
mkdir -p "$D"
M=$(date -u +%Y-%m)
URL="https://download.db-ip.com/free/dbip-city-lite-$M.mmdb.gz"
TMP="$D/.dbip-city-lite.mmdb.gz.tmp"
OUT="$D/.dbip-city-lite.mmdb.tmp"
curl -fsS --max-time 600 --retry 2 -o "$TMP" "$URL" || { echo "$(date -u +%F) geoip: download failed for $M"; rm -f -- "$TMP"; exit 1; }
gzip -t "$TMP"
gunzip -c "$TMP" > "$OUT"
rm -f -- "$TMP"
/usr/bin/python3 "$L/home_geo.py" --check "$OUT"
if [ -f "$D/dbip-city-lite.mmdb" ]; then cp -p "$D/dbip-city-lite.mmdb" "$D/dbip-city-lite.mmdb.prev"; fi
mv -f -- "$OUT" "$D/dbip-city-lite.mmdb"
echo "$M" > "$D/VERSION"
echo "$(date -u +%F) geoip: installed DB-IP Lite city $M ($(stat -c %s "$D/dbip-city-lite.mmdb") bytes)"
