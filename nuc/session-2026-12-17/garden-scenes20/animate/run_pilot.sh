#!/bin/sh
# run_pilot.sh - run animate_test.py for wan then ltx, each only when the GPU has >= 10.5 GB free.
# Why: 12-17 first Wan run stalled at 0% GPU because Ollama loaded gemma4 (8 GB) mid-run; interactive
# Ollama work has priority (same rule as imagine), so we wait for it to unload (keep-alive ~5-30 min).
# Usage (Git Bash on the PC): sh run_pilot.sh "motion prompt"
cd "$(dirname "$0")" || exit 1
MOTION=${1:-"flowers and foxgloves sway softly in a light breeze, leaves flutter, soft clouds drift slowly"}
for m in wan ltx; do
  while :; do
    free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
    [ "$free" -ge 10500 ] && break
    echo "$(date +%H:%M) waiting for GPU: ${free} MB free"; sleep 60
  done
  MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e HF_HUB_OFFLINE=0 -v ai-stack_animate_models:/models \
    -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/animate:/work" ai-stack/animate-pilot \
    python animate_test.py $m cottage-summer.webp cottage-$m.mp4 "$MOTION" > run-$m.log 2>&1
  tail -2 run-$m.log
done
# Hand the model-file cache back to Windows (Jason 12-17).
docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
