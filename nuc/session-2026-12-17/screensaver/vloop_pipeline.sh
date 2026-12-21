#!/bin/bash
# vloop_pipeline.sh - every 5 min: pull finished 360p downloads from the Pi (metube /tmp/vids), cut one loop each on
# the PC (cut_vloops.py), push new clips to NUC /mnt/vault/media/screensaver/video. Stops when all 4 Pi workers say
# FINISHED and the last batch is done. Log: vloop_pipeline.log.
cd "$(dirname "$0")"
PY=C:/Users/USER/.venvs/cardart/Scripts/python.exe
while true; do
  done_workers=$(ssh -p 850 jason@100.64.0.11 'docker exec metube sh -c "cat /tmp/vids_b*.out"' 2>/dev/null | grep -c FINISHED)
  for f in $(ssh -p 850 jason@100.64.0.11 'docker exec metube sh -c "cd /tmp/vids && ls *.mp4"' 2>/dev/null); do
    [ -s "vraw/$f" ] || ssh -p 850 jason@100.64.0.11 "docker exec metube cat /tmp/vids/$f" > "vraw/$f"
  done
  "$PY" -X utf8 cut_vloops.py vraw vout 2>&1 | grep -E "loop|SKIP"
  new=$(find vout -name "*.mp4" -newer .uploaded 2>/dev/null; [ -e .uploaded ] || ls vout/*.mp4)
  [ -n "$new" ] && scp -q $new server@100.64.0.10:/mnt/vault/media/screensaver/video/ && touch .uploaded
  echo "$(date +%H:%M) raw $(ls vraw | wc -l) clips $(ls vout | wc -l) workers_done $done_workers"
  [ "$done_workers" -ge 3 ] && { echo PIPELINE_DONE; break; }
  sleep 300
done
