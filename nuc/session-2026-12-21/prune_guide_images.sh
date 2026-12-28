#!/usr/bin/env bash
# Delete Jellyfin Live TV guide pictures older than 20 hours (one day; Jason 12-21 "clear it in 24 hours"). NUC: ~/nuc-homelab/livetv/prune_guide_images.sh,
# daily 08:50 (after the 08:30 merge + guide refresh). 2026-12-21, ticket P2-OPS-jellyfin-metadata-54g-nuc-disk-move.
#
# WHY: /config/metadata/livetv was 54G of the 54G "Jellyfin metadata" (library artwork is 6.9 MB). Every daily
# guide refresh downloads ~7,000 program pictures (Pluto/Samsung/Xumo icons in out/guide.xml) and Jellyfin never
# deletes old ones: 70,407 folders for 9,763 programs, +3 GB a day, and all of it went into the nightly dump.
# Each daily refresh (08:30) makes new program entries with new picture folders, so at 08:50 everything older
# than 20 h belongs to the previous refresh. WAS: 4 days (first version, same morning).
# If a refresh fails, yesterday's guide shows without pictures until the next one.
# Measured 12-21 before the first run: 45,736 files / 44.3G older than 4 days, 22,037 newer.
set -euo pipefail
LOG=/home/user/logs/livetv-prune.log
docker exec jellyfin sh -c '
  cd /config/metadata/livetv || exit 1
  n=$(find . -type f -mmin +1200 | wc -l)
  find . -type f -mmin +1200 -delete
  find . -mindepth 1 -type d -empty -delete
  echo "deleted $n files; left $(find . -type f | wc -l) files, $(du -sh . | cut -f1)"
' | sed "s/^/$(date -Is) /" >> "$LOG"
tail -1 "$LOG"
