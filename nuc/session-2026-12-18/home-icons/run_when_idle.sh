#!/usr/bin/env bash
# run_when_idle.sh (2026-12-18): wait for the RTX 4070 to be free, then draw the /home card icons.
# Jason: "use it when it's free or add it to the queue" -> chose "auto-run when idle".
# Idle = GPU utilisation < 15 % AND memory used < 3000 MiB on 5 checks in a row, 60 s apart (another session's
# job between steps can dip for a few seconds; 5 minutes quiet means it is really done). Gives up after 24 h.
# Then: draw (imagine via the kitchen container, same as garden-art), key to RGBA + contact sheet, write DONE.
# Log: run.log next to this file. Re-run safe: draw_batch skips pictures that exist.
set -u
D="$(cd "$(dirname "$0")" && pwd)"
LOG="$D/run.log"
log() { echo "$(date '+%F %T') $*" >> "$LOG"; }
log "waiting for idle GPU"
quiet=0; tries=0
while [ $quiet -lt 5 ]; do
  read -r util mem < <(nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader,nounits | tr -d ',' )
  if [ "${util:-100}" -lt 15 ] && [ "${mem:-99999}" -lt 3000 ]; then quiet=$((quiet + 1)); else quiet=0; fi
  tries=$((tries + 1))
  if [ $tries -gt 1440 ]; then log "gave up after 24 h (last util=$util mem=$mem)"; exit 1; fi
  sleep 60
done
log "GPU idle (util=$util mem=$mem); drawing"
export MSYS_NO_PATHCONV=1
docker cp "$D/draw_batch.py" kitchen:/tmp/draw_batch.py && docker cp "$D/jobs.json" kitchen:/tmp/home-icons-jobs.json || { log "docker cp failed"; exit 1; }
docker exec kitchen python /tmp/draw_batch.py /tmp/home-icons-jobs.json >> "$LOG" 2>&1
rm -rf "$D/raw" && docker cp kitchen:/tmp/home-icons "$D/raw" || { log "copy back failed"; exit 1; }
python "$D/key_icons.py" "$D/raw" "$D/keyed" >> "$LOG" 2>&1
docker exec kitchen python -c "import httpx; httpx.post('http://imagine:8020/release', timeout=60)" >/dev/null 2>&1   # hand the VRAM back (garden-scenes20 note)
log "DONE $(ls "$D/raw" | wc -l) drawn"
touch "$D/DONE"
