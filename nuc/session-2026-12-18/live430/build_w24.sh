#!/bin/sh
# 12-19 4:30 job (Jason 12-18 OK): AFK worktree ~/afk-wt-1218 -> live, as w24. Stages merged files in /tmp/w24/{wall,ss}.
# Live gained work after the worktree branched (12-18 23:00 AFK push, 12-18 audit fixes, 12-19 tree map + sun hook),
# so files are 3-way merged (base = worktree baseline 7ca2805, ours = live, theirs = worktree), conflicts take the
# worktree (newer versions of the same AFK changes), then the 12-19 pieces are re-applied (sun hook here, tree map by
# engine_overlay.py at install). Ivy-pond beta layers and plate are NOT taken (beta only); manifests only gain damage.
set -e
WT=~/afk-wt-1218; WALL=~/nuc-homelab/web/public/wall/living; SS=/mnt/vault/media/screensaver/app
/bin/rm -rf /tmp/w24; mkdir -p /tmp/w24/wall /tmp/w24/ss/living /tmp/w24/b
m() {   # m OUT LIVE WTPATH : merge LIVE with the worktree file, LF endings, worktree wins conflicts
  git -C $WT show 7ca2805:$3 2>/dev/null | tr -d '\r' > /tmp/w24/b/base; tr -d '\r' < $2 > /tmp/w24/b/ours; tr -d '\r' < $WT/$3 > /tmp/w24/b/theirs
  git merge-file --theirs -p /tmp/w24/b/ours /tmp/w24/b/base /tmp/w24/b/theirs > $1 || true
  if grep -q '^<<<<<<<\|^>>>>>>>' $1; then echo "conflict markers left in $1"; exit 1; fi
}
for f in living.js living-sky.js living-shader.js living-clouds.js living-story.js; do
  m /tmp/w24/wall/$f $WALL/$f living/$f; m /tmp/w24/ss/living/$f $SS/living/$f living/$f
done
for f in living-damage.js living-lens.js; do tr -d '\r' < $WT/living/$f > /tmp/w24/wall/$f; cp /tmp/w24/wall/$f /tmp/w24/ss/living/$f; done
m /tmp/w24/ss/screen.js $SS/screen.js screen.js
m /tmp/w24/ss/screen-osd.js $SS/screen-osd.js screen-osd.js
m /tmp/w24/ss/index.html $SS/index.html index.html
m /tmp/w24/ss/living.html $SS/living.html living.html
# 12-19 sun hook for add-ons (sky.sunAt), lost where the worktree rewrote drawSun's first line
python3 - <<'PY'
import glob
old = "    if (a < .02) return;\n    const alt = L.s.alt, cx = L.SB[0] * w, cy = H * bandF(alt), r = .028 * sc.h / ROWS() * H * grow(alt), lo = lowK(alt);\n"
new = ("    if (a < .02) { sky.sunAt = null; return; }\n    const alt = L.s.alt, cx = L.SB[0] * w, cy = H * bandF(alt), r = .028 * sc.h / ROWS() * H * grow(alt), lo = lowK(alt);\n"
       "    sky.sunAt = [L.SB[0], cy / band.height, a];   // 12-19 read-only for add-ons (hang: leaves over the sun): x of the strip width, y in strip heights from its top (>1 = on the photo's sky rows)\n")
for p in ("/tmp/w24/wall/living-sky.js", "/tmp/w24/ss/living/living-sky.js"):
    s = open(p).read()
    if "sky.sunAt = [" in s: print(p, "sun hook kept"); continue
    assert s.count(old) == 1, p; open(p, "w").write(s.replace(old, new)); print(p, "sun hook re-added")
PY
# versions: every ?v= on the screensaver pages -> w24
sed -i -E 's/\?v=20261218(w23|afk1)/?v=20261219w24/g' /tmp/w24/ss/index.html /tmp/w24/ss/living.html
grep -o '?v=[0-9a-z]*' /tmp/w24/ss/index.html /tmp/w24/ss/living.html | sort | uniq -c
for f in /tmp/w24/wall/*.js /tmp/w24/ss/*.js /tmp/w24/ss/living/*.js; do node --check $f; done; echo syntax-ok
