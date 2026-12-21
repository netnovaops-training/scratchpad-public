#!/usr/bin/env bash
# /home v2.2 LIVE apply (2026-11-24, Jason approved this round). Run on the NUC as server, from ~/sandbox/home-v22:
#   bash apply-v22.sh
# Expects next to it: gen/{home_v2.py,test_home_v2.py,home_cal.py,test_home_cal.py,home_geo.py,test_home_geo.py,
# geoip_update.sh} and site/{index.html,home.css,home.js}. The DB-IP file is already in ~/nuc-homelab/geoip/
# (geoip_update.sh ran once from the sandbox). Backups go to ~/archive/2026-11-24/home-v22/ first; rollback = README.
# Literal paths only. Caddyfile and crontab are edited in place (same inode for the bind mount).
set -euo pipefail
A=/home/user/archive/2026-11-24/home-v22
L=/home/user/learning-src
W=/home/user/nuc-homelab/web/public/wall
C=/home/user/nuc-homelab/web/Caddyfile.nuc
G=/home/user/nuc-homelab/home-cards/home_v2.json
S=/home/user/sandbox/home-v22

# 0. backups
mkdir -p "$A"
cp -p "$W/index.html" "$W/home.css" "$W/home.js" "$A/"
cp -p "$L/home_v2.py" "$L/test_home_v2.py" "$L/home_cal.py" "$L/test_home_cal.py" "$A/"
cp -p "$C" "$A/Caddyfile.nuc"
cp -p "$G" "$A/home_v2.json"
crontab -l > "$A/crontab.txt"
echo "0 backups in $A: $(ls "$A" | wc -l) files"

# 1. generator, helper (/wx), GeoIP reader + monthly update
cp "$S/gen/home_v2.py" "$S/gen/test_home_v2.py" "$S/gen/home_cal.py" "$S/gen/test_home_cal.py" \
   "$S/gen/home_geo.py" "$S/gen/test_home_geo.py" "$S/gen/geoip_update.sh" "$L/"
chmod +x "$L/geoip_update.sh"
( cd "$L" && python3 -m unittest test_home_v2 test_home_cal test_home_geo 2>&1 | tail -1 )
python3 "$L/home_geo.py" --check /home/user/nuc-homelab/geoip/dbip-city-lite.mmdb

# 2. per-person themes: an empty map (role defaults) next to the metrics grants; existing keys kept
python3 - <<'PY'
import json
p = "/home/user/nuc-homelab/home-cards/home_v2.json"
d = json.load(open(p))
d.setdefault("themes", {})
d["_themes_note"] = ("Per-person theme by sign-in email: horizon, grove, harbor, aurora or ember. "
                     "Anyone not listed gets the role default: owner horizon, family grove, guests harbor.")
with open(p, "w") as f:
    json.dump(d, f, indent=2); f.write("\n")
print("2 home_v2.json: themes map present,", len(d["themes"]), "set")
PY

# 3. Caddy: /home/wx -> the helper, with the real client address (PROXY protocol from haproxy, trusted from
#    127.0.0.1 only) in X-Home-IP. header_up REPLACES any X-Home-IP a browser sends.
python3 - <<'PY'
p = "/home/user/nuc-homelab/web/Caddyfile.nuc"
s = open(p).read()
old = "\t\t\t@home_writes not method GET HEAD\n"
new = ("\t\t\t# 2026-11-24 (v2.2): weather where you are. home_cal.py looks the city up in the vendored DB-IP Lite\n"
       "\t\t\t# file from {remote_host} (the real address after haproxy's PROXY header) and drops the address.\n"
       "\t\t\t@home_wx path /wx\n"
       "\t\t\treverse_proxy @home_wx 127.0.0.1:8793 {\n"
       "\t\t\t\theader_up X-Home-IP {remote_host}\n"
       "\t\t\t}\n" + old)
assert s.count(old) == 1 and "@home_wx" not in s, "anchor not found or already applied; Caddyfile left unchanged"
s = s.replace(old, new)
with open(p, "r+") as f:      # same inode: the container's bind mount keeps seeing this file
    f.seek(0); f.write(s); f.truncate()
print("3 Caddyfile edited in place")
PY
docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1 && echo "3 caddy validate OK" || { cat "$A/Caddyfile.nuc" > "$C"; echo "3 caddy validate FAILED: restored"; exit 1; }
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1 && echo "3 caddy reloaded"

# 4. monthly GeoIP update (3rd of the month, 05:17 UTC-ish local; DB-IP publishes on the 1st)
if ! crontab -l | grep -q geoip_update; then
  ( crontab -l; echo "17 5 3 * * /home/user/learning-src/geoip_update.sh >> /home/user/geoip-update.log 2>&1" ) | crontab -
fi
echo "4 cron: $(crontab -l | grep -c geoip_update) geoip line"

# 5. restart the helper (cron's home_cal_ensure.sh keeps one copy; start it now)
PID=$(pgrep -f '^/usr/bin/python3 /home/user/learning-src/home_cal.py$' || true); [ -n "$PID" ] && kill "$PID"
sleep 1
setsid nohup /home/user/learning-src/home_cal_ensure.sh >/dev/null 2>&1 < /dev/null &
echo "5 home_cal restarted"

# 6. the page
cp "$S/site/index.html" "$S/site/home.css" "$S/site/home.js" "$W/"
echo "6 page copied"

# 7. restart the wall daemon: kill it, wall_ensure.sh starts it again
PID=$(pgrep -f '^/usr/bin/python3 /home/user/learning-src/wall_snapshot.py$' || true); [ -n "$PID" ] && kill "$PID"
setsid nohup /home/user/learning-src/wall_ensure.sh >/dev/null 2>&1 < /dev/null &
echo "7 wall daemon restarted"
