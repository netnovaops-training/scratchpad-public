#!/bin/sh
# run_fast.sh - fast settings on the rose patch (Jason 12-17: go fast unless it stops looking realistic).
# 1) LTX 512x512x49, 30 steps  2) Wan 512x512x49, 20 steps, guidance off. Logs run-fast-*.log.
cd "$(dirname "$0")" || exit 1
M="rose and flower heads sway gently in a light breeze, leaves flutter softly"
run() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e HF_HUB_OFFLINE=0 $1 -v ai-stack_animate_models:/models \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/animate:/work" ai-stack/animate-pilot \
  python animate_test.py $2 patch-roses.png $3 "$M" > run-fast-$2.log 2>&1; tail -1 run-fast-$2.log; }
run "-e W=512 -e H=512 -e N=49 -e S=30" ltx patch-roses-ltx.mp4
run "-e W=512 -e H=512 -e N=49 -e S=20 -e G=1" wan patch-roses-wan-fast.mp4
# Hand the model-file cache back to Windows (Jason 12-17 "clear it faster"; dropcache alone rarely fires with 48 containers busy).
docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
