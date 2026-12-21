#!/usr/bin/env bash
# vault-mirror.sh - plain, readable copies of the NUC's documents and site data on the USB SSD (/mnt/vault), so
# the SSD works as the fast "hub" Jason asked for (2026-11-16: "mostly the site data on it and documents and
# media ... the backup of the library and ... the central hub for all the website for both computers").
#
#   ~/documents          -> /mnt/vault/documents/        (everyone's notes + the Kavita library books)
#   ~/nuc-homelab/web    -> /mnt/vault/site/nuc/web/     (Caddy site files, wall cards, public pages)
#   ~/learning-src       -> /mnt/vault/site/nuc/learning-src/  (the page scripts: /todo, /receipts, /home...)
#   ~/money-autopilot    -> /mnt/vault/site/nuc/money-autopilot/ (budget scripts, no node_modules)
#
# COPY, NOT MIRROR (no --delete), the same choice drive-sync.sh makes: a file deleted at the source stays here.
# The 11-15 home wipe is exactly the event a --delete mirror would have copied onto the SSD within a night.
# Versions/history live in Kopia (kopia-vault.sh); this is the "open it and read it" copy. The `site/` and
# `media/` folders were made by Claude 11-16 (root-owned /mnt/vault, made via a root container, chowned to server).
#   cron: 0 3 * * * /home/user/bin/vault-mirror.sh >> /home/user/vault-mirror.log 2>&1
set -uo pipefail
mountpoint -q /mnt/vault || { echo "[$(date '+%F %T')] /mnt/vault not mounted; skipped"; exit 1; }
X=(--exclude node_modules/ --exclude target/ --exclude .cache/ --exclude __pycache__/ --exclude '*.log' --exclude .venv/)
ok=1
cp_tree() { mkdir -p "$2" && rsync -a "${X[@]}" "$1" "$2" || { echo "FAILED: $1"; ok=0; }; }
cp_tree /home/user/documents/        /mnt/vault/documents/
cp_tree /home/user/nuc-homelab/web/  /mnt/vault/site/nuc/web/
cp_tree /home/user/learning-src/     /mnt/vault/site/nuc/learning-src/
cp_tree /home/user/money-autopilot/  /mnt/vault/site/nuc/money-autopilot/
# 2026-12-01: TODO-ALL.md was retired by the ticket system (one file per ticket in ~/nuc-homelab/tickets/,
# generated index TODO.md). The old line `cp -p .../TODO-ALL.md` would have failed from the 12-02 03:00 run on
# (found by break_finder.py the day of the cut-over). The old TODO-ALL.md copy on the SSD stays as it was.
cp_tree /home/user/nuc-homelab/tickets/ /mnt/vault/site/nuc/tickets/
cp -p /home/user/nuc-homelab/TODO.md /mnt/vault/site/nuc/TODO.md || { echo "FAILED: TODO.md"; ok=0; }   # generated ticket index (/todo page)
[ "$ok" = 1 ] && echo "[$(date '+%F %T')] vault mirror done (documents $(du -sh /mnt/vault/documents 2>/dev/null | cut -f1), site $(du -sh /mnt/vault/site 2>/dev/null | cut -f1))" || exit 1
