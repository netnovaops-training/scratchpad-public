#!/bin/sh
# run_vace.sh - Wan 2.1 VACE 1.3B masked test on the rose patch (12-17), after the ltxloop run frees the GPU.
cd "$(dirname "$0")" || exit 1
while docker ps --format '{{.Image}}' | grep -q animate-pilot; do sleep 30; done
MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e HF_HUB_OFFLINE=0 -v ai-stack_animate_models:/models \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/animate:/work" ai-stack/animate-pilot \
  python animate_test.py vace patch-roses.png patch-roses-vace.mp4 \
  "rose and flower heads sway gently in a light breeze, leaves flutter softly" > run-vace.log 2>&1
tail -1 run-vace.log
docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
