#!/bin/sh
# 12-19 ivy beta rebuild: approval page (out/) + app (beta shell + add-ons) + a COPY of the live engine (wall/living,
# with the approved ravens). The old 12-18 beta (worktree engine, 10 changes) is replaced; live is never touched.
set -e
cd "$(dirname "$0")"; V=20261219d6
D=nuc-homelab/web/public/wall/ivy-beta
ssh server@100.64.0.10 "cd ~/$D && rm -rf app shots index.html beta.css beta.js && mkdir -p app"
tar cf - -C out . | ssh server@100.64.0.10 "tar xf - -C ~/$D"
tar cf - -C app . | ssh server@100.64.0.10 "tar xf - -C ~/$D/app"
ssh server@100.64.0.10 "cd ~/$D && rsync -a --exclude '*.before*' --exclude '*.pre-*' ~/nuc-homelab/web/public/wall/living/ app/living/ && \
  sed -i 's/BETAV/$V/g' index.html app/beta.html app/beta-mount.js && du -sh . && ls . app app/addons"
ssh server@100.64.0.10 "python3 -" < engine_overlay.py   # beta-only tree-map sway (live engine untouched)
