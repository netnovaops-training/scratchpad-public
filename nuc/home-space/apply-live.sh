#!/usr/bin/env bash
# Space scene LIVE swap (2026-11-24, Jason: "Make it live. The space page."). Run on the NUC as server from
# ~/sandbox/home-space-live/ (a copy of D:\scratchpad\nuc\home-space\live\ plus the two generator files).
# Order: check the live files are the ones this was built on, back up, generator + tests, key ref + layout,
# page files, restart the wall daemon. Rollback: README.md "Rollback".
set -euo pipefail
SRC=/home/user/sandbox/home-space-live
A=/home/user/archive/2026-11-24/home-space-live
W=/home/user/nuc-homelab/web/public/wall
L=/home/user/learning-src
H=/home/user/nuc-homelab/home-cards

# 0. built on these exact live files (v2.2 + audit fixes); anything else changed since = stop
echo "ef8d5973b8a01fe1729b57a5fa477423  $W/index.html
f6a096601a4852dde2efed90d7165b0d  $W/home.css
56f6c483489feff61f128c9b72ace4ab  $W/home.js
9f0a40dffe2cd3cdcd8cce4a572b8b8d  $L/home_v2.py
5edb02b14ad947bc445899dc4ddb1b29  $L/test_home_v2.py" | md5sum -c --quiet

# 1. backups
mkdir -p "$A"
cp -p "$W/index.html" "$W/home.css" "$W/home.js" "$L/home_v2.py" "$L/test_home_v2.py" "$H/home_v2.json" "$H/home.refs" "$A/"
[ -e "$W/scenes" ] && { echo "scenes/ already exists"; exit 1; }

# 2. generator + tests
cp "$SRC/home_v2.py" "$SRC/test_home_v2.py" "$L/"
(cd "$L" && python3 -m unittest test_home_v2 2>&1 | tail -1)

# 3. key reference (name only; the value stays in Proton Pass) and Jason's layout
grep -q '^HOME_SEED_KEY=' "$H/home.refs" || printf 'HOME_SEED_KEY=pass://NUC services/HOME_SEED_KEY (2026-11-24)/Key\n' >> "$H/home.refs"
python3 - "$H/home_v2.json" <<'PY'
import json, sys
p = sys.argv[1]
d = json.load(open(p))
d["layouts"] = {"user1@example.com": "space"}
d["_layouts_note"] = ("2026-11-24: per person 'space' (a scene in wall/scenes/<name>/) or 'classic' (the card list); "
                      "missing = classic. Scenes later: jungle, beach, sunset (home_v2.py SCENES + wall/home.js SCENES).")
with open(p, "w") as f:      # in place: keeps the file's 0600 mode
    json.dump(d, f, indent=1)
PY

# 4. page files
mkdir -p "$W/scenes/space"
install -m 644 "$SRC/index.html" "$SRC/home.css" "$SRC/home.js" "$W/"
install -m 644 "$SRC/scenes/space/index.html" "$SRC/scenes/space/space.css" "$SRC/scenes/space/home.js" "$SRC/scenes/space/system.js" "$W/scenes/space/"
chmod 755 "$W/scenes" "$W/scenes/space"

# 5. restart the wall daemon under pass run (wall_ensure.sh) so it gets HOME_SEED_KEY
PID=$(pgrep -f '^/usr/bin/python3 /home/user/learning-src/wall_snapshot.py$' || true)
[ -n "$PID" ] && kill "$PID"
sleep 2
setsid nohup /home/user/learning-src/wall_ensure.sh >/dev/null 2>&1 < /dev/null &
echo "swapped; daemon restarting"
