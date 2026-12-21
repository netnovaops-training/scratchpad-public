#!/bin/sh
# photoprism-first-index.sh (2026-11-24): one-shot first full index of the NAS Pictures library.
# Started by ONE crontab line tagged "photoprism-first-index-oneshot" (23:30 on 2026-11-24); the first thing
# this script does is delete that line, so it never fires again. Runs at most 7.5 h (stops 07:00) so the
# index does not load the NUC in the daytime; PhotoPrism's own nightly index (PHOTOPRISM_INDEX_SCHEDULE,
# 02:30) carries on from where it stopped (indexing skips files already done).
# Sandbox rate 11-24: ~2.4 files/s with 2 workers -> ~16 h for 138k files, so expect 2-3 nights.
LOG=/mnt/vault/photoprism/first-index.log
crontab -l | grep -v 'photoprism-first-index-oneshot' | crontab -
echo "start $(date -Is)" >> "$LOG"
docker exec nuc-homelab-photoprism-1 timeout 27000 photoprism index >> "$LOG" 2>&1
rc=$?
echo "end $(date -Is) rc=$rc" >> "$LOG"
