#!/bin/sh
# 12-19 4:30 w24 install (after build_w24.sh staged /tmp/w24). Backups first; files written with cat > (same inode).
set -e
WT=~/afk-wt-1218; WALL=~/nuc-homelab/web/public/wall/living; WP=~/nuc-homelab/web/public/wall; SS=/mnt/vault/media/screensaver/app
B=~/archive/2026-12-19/w24; mkdir -p $B/wall $B/ss/living
for f in living.js living-sky.js living-shader.js living-clouds.js living-story.js manifest.json; do cp $WALL/$f $B/wall/; cp $SS/living/$f $B/ss/living/; done
cp $WP/garden.js $WP/index.html $B/wall/; cp $SS/screen.js $SS/screen-osd.js $SS/index.html $SS/living.html $B/ss/
echo "backups in $B"
for d in $WALL/ivy-pond $SS/living/ivy-pond; do cp -n $WT/living/ivy-pond/damage-heads-v1.json $WT/living/ivy-pond/damage-repair-v1.webp $d/; done
cp -n $WALL/ivy-pond/foliage-t1.webp $SS/living/ivy-pond/
for f in living.js living-sky.js living-shader.js living-clouds.js living-story.js living-damage.js living-lens.js; do cat /tmp/w24/wall/$f > $WALL/$f; cat /tmp/w24/ss/living/$f > $SS/living/$f; done
for f in screen.js screen-osd.js index.html living.html; do cat /tmp/w24/ss/$f > $SS/$f; done
python3 - <<'PY'
import json
for p in ("/home/user/nuc-homelab/web/public/wall/living/manifest.json", "/mnt/vault/media/screensaver/app/living/manifest.json"):
    d = json.load(open(p)); lp = [s for s in d["scenes"] if s["id"] == "ivy-pond"]; assert len(lp) == 1
    lp[0]["damage_heads"] = "living/ivy-pond/damage-heads-v1.json"; lp[0]["damage_repair"] = "living/ivy-pond/damage-repair-v1.webp"
    with open(p, "r+") as h: h.seek(0); h.write(json.dumps(d, indent=1)); h.truncate()
    print(p, "damage added")
import pathlib
g = pathlib.Path("/home/user/nuc-homelab/web/public/wall/garden.js"); s = g.read_text()
old = '["living.js", "living-clouds.js", "living-shader.js", "living-sky.js", "living-story.js"]'
assert s.count(old) == 1 and s.count("20261219ts01") == 1
s = s.replace(old, '["living.js", "living-clouds.js", "living-shader.js", "living-sky.js", "living-story.js", "living-damage.js", "living-lens.js"]').replace("20261219ts01", "20261219w24")
with open(g, "r+") as h: h.seek(0); h.write(s); h.truncate()
i = pathlib.Path("/home/user/nuc-homelab/web/public/wall/index.html"); t = i.read_text(); assert t.count("garden.js?v=20261219ts01") == 1
with open(i, "r+") as h: h.seek(0); h.write(t.replace("garden.js?v=20261219ts01", "garden.js?v=20261219w24")); h.truncate()
print("garden.js list + versions w24")
PY
