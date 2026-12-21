#!/bin/sh
# 12-18 ivy-pond beta deploy (Jason-only page /home/ivy-beta/, Caddy gate added first, 404 for anyone else).
# PC: sends the approval page (out/) + shots; NUC: copies the worktree scene app into ivy-beta/app/ with a beta
# version string. Live ivy-pond (relax, /screen, /home wall) is never touched. Run from the PC beta folder.
set -e
D=nuc-homelab/web/public/wall/ivy-beta
ssh server@100.64.0.10 "mkdir -p ~/$D/app ~/$D/shots"
scp -q out/index.html out/beta.css out/beta.js server@100.64.0.10:$D/
scp -q out/shots/*.jpg server@100.64.0.10:$D/shots/
ssh server@100.64.0.10 "cd ~/afk-wt-1218 && cp living.html living-screen.css living-screen.js ~/$D/app/ && \
  rsync -a --delete --exclude '*.before*' living/ ~/$D/app/living/ && \
  sed -i 's/?v=20261218w23/?v=20261218b1/g' ~/$D/app/living.html && \
  du -sh ~/$D && ls ~/$D ~/$D/app"
