#!/usr/bin/env bash
# /home v2.1 LIVE apply (2026-11-24, Jason approved this round). Run on the NUC as server, from ~/sandbox/home-v21:
#   bash apply-v21.sh
# Expects next to it: gen/{home_v2.py,test_home_v2.py,home_cal.py,test_home_cal.py,home_cal_ensure.sh} and
# site/{index.html,home.css,home.js}. Backups go to ~/archive/2026-11-24/home-v21/ first; rollback = README-V21.md.
# Literal paths only. Caddyfile and crontab are edited in place (same inode for the bind mount).
set -euo pipefail
A=/home/user/archive/2026-11-24/home-v21
L=/home/user/learning-src
W=/home/user/nuc-homelab/web/public/wall
C=/home/user/nuc-homelab/web/Caddyfile.nuc
S=/home/user/sandbox/home-v21

# 0. backups
mkdir -p "$A"
cp -p "$W/index.html" "$W/home.css" "$W/home.js" "$A/"
cp -p "$L/home_v2.py" "$L/test_home_v2.py" "$L/wall_snapshot.py" "$L/home_cards.py" "$A/"
cp -p "$C" "$A/Caddyfile.nuc"
crontab -l > "$A/crontab.txt"
echo "0 backups in $A: $(ls "$A" | wc -l) files"

# 1. generator + calendar proxy
cp "$S/gen/home_v2.py" "$S/gen/test_home_v2.py" "$S/gen/home_cal.py" "$S/gen/test_home_cal.py" "$S/gen/home_cal_ensure.sh" "$L/"
chmod +x "$L/home_cal_ensure.sh"

# 2. Studio offline (Jason 11-24): its catalog line becomes a comment; 3. PC CPU metric renamed by windows_exporter
python3 - <<'PY'
from pathlib import Path
p = Path("/home/user/learning-src/home_cards.py"); s = p.read_text()
old = '    ("studio", "Projects", "Pee-Wee Studio", "Manage the tribute.", "https://studio.home.example.net/", "#c8452c"),\n'
if old in s:
    s = s.replace(old, "    # 2026-11-24: Studio taken offline by Jason (Caddy answers 503). To bring it back, uncomment:\n    # " + old.lstrip())
    p.write_text(s)
p = Path("/home/user/learning-src/wall_snapshot.py"); s = p.read_text()
old = """    "pc_cpu": '100*(1-avg(rate(windows_cpu_time_total{job="pc",mode="idle"}[2m])))',\n"""
new = ("    # 2026-11-24: windows_exporter renamed windows_cpu_time_total -> windows_cpu_time_seconds_total (the PC's CPU\n"
       "    # showed a dash since the update); the old name stays as a fallback for an older exporter.\n"
       """    "pc_cpu": '100*(1-avg(rate(windows_cpu_time_seconds_total{job="pc",mode="idle"}[2m]) or """
       """rate(windows_cpu_time_total{job="pc",mode="idle"}[2m])))',\n""")
if old in s:
    p.write_text(s.replace(old, new))
print("2-3 catalog + snapshot edited")
PY

# 4. metrics grant list (empty: only Jason until he adds someone). Outside wall/, never served.
mkdir -p /home/user/nuc-homelab/home-cards   # did not exist on 2026-11-24: the first run stopped here once
G=/home/user/nuc-homelab/home-cards/home_v2.json
if [ ! -f "$G" ]; then
  printf '{\n  "_note": "People (sign-in emails) allowed to see the metrics on /home besides the owner. Family only; guests never.",\n  "metrics_grants": []\n}\n' > "$G"
  chmod 600 "$G"
fi

# 5. Caddy: Jason-only data files + the calendar proxy route, edited in place
python3 - <<'PY'
p = "/home/user/nuc-homelab/web/Caddyfile.nuc"
s = open(p).read()
old_logs = "\t\t\t@home_logs_not_jason {\n\t\t\t\tpath /logs.json\n"
new_logs = ("\t\t\t# 2026-11-24 (v2.1): every metrics file is Jason-only like logs.json. Checked first: only the old wall\n"
            "\t\t\t# page backups read them through /home/ (the dashboard host only redirects here).\n"
            "\t\t\t@home_logs_not_jason {\n\t\t\t\tpath /logs.json /data.json /machines.json /uptime.json /net.json\n")
old_w = "\t\t\t@home_writes not method GET HEAD\n"
new_w = ("\t\t\t# 2026-11-24 (v2.1): the Calendar card's stateless ICS proxy (learning-src/home_cal.py, loopback only).\n"
         "\t\t\t# The link travels in the POST body (never in a URL or a log); 8 KB at most.\n"
         "\t\t\t@home_cal path /cal/events\n"
         "\t\t\trequest_body @home_cal {\n\t\t\t\tmax_size 8KB\n\t\t\t}\n"
         "\t\t\treverse_proxy @home_cal 127.0.0.1:8793\n" + old_w)
assert s.count(old_logs) == 1 and s.count(old_w) == 1, "anchors not found; Caddyfile left unchanged"
s = s.replace(old_logs, new_logs).replace(old_w, new_w)
with open(p, "r+") as f:      # same inode: the container's bind mount keeps seeing this file
    f.seek(0); f.write(s); f.truncate()
print("5 Caddyfile edited in place")
PY
docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1 && echo "5 caddy validate OK" || { cat "$A/Caddyfile.nuc" > "$C"; echo "5 caddy validate FAILED: restored"; exit 1; }
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1 && echo "5 caddy reloaded"

# 6. calendar proxy: cron keeps one copy running (flock); start it now
if ! crontab -l | grep -q home_cal_ensure; then
  ( crontab -l; echo "@reboot sleep 75 && /home/user/learning-src/home_cal_ensure.sh"; echo "*/5 * * * * /home/user/learning-src/home_cal_ensure.sh" ) | crontab -
fi
setsid nohup /home/user/learning-src/home_cal_ensure.sh >/dev/null 2>&1 < /dev/null &
echo "6 cron + home_cal started"

# 7. the page
cp "$S/site/index.html" "$S/site/home.css" "$S/site/home.js" "$W/"
echo "7 page copied"

# 8. restart the wall daemon (README): kill it, wall_ensure.sh starts it again
PID=$(pgrep -f '^/usr/bin/python3 /home/user/learning-src/wall_snapshot.py$' || true); [ -n "$PID" ] && kill "$PID"
setsid nohup /home/user/learning-src/wall_ensure.sh >/dev/null 2>&1 < /dev/null &
echo "8 wall daemon restarted"
