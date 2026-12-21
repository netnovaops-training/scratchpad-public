#!/bin/sh
# 12-19 Jason "3 ok": per-tree sway goes live. Backups, upload the map, patch wall/living in place, bump the /home version.
set -e
cd "$(dirname "$0")"
L=nuc-homelab/web/public/wall
ssh server@100.64.0.10 "mkdir -p ~/archive/2026-12-19/live-treemap && cd ~/$L && cp living/living-shader.js living/living-sky.js living/manifest.json garden.js index.html ~/archive/2026-12-19/live-treemap/"
scp -q app/living/ivy-pond/foliage-t1.webp server@100.64.0.10:$L/living/ivy-pond/foliage-t1.webp
ssh server@100.64.0.10 "python3 - live" < engine_overlay.py
ssh server@100.64.0.10 "cd ~/$L && python3 - <<'PY'
import pathlib
for f in ('garden.js', 'index.html'):
    p = pathlib.Path(f); s = p.read_text(); assert s.count('20261219rv01') == 1, f
    with open(f, 'r+') as h: h.seek(0); h.write(s.replace('20261219rv01', '20261219ts01')); h.truncate()
print('version 20261219ts01')
PY
node --check living/living-sky.js && node --check living/living-shader.js && node --check garden.js && echo syntax-ok"
