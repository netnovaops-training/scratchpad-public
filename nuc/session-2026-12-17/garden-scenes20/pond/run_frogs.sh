#!/bin/sh
# run_frogs.sh - 12-17: frog cluster (paint-frogs-12) breathing, one jumps in (C tile, mask = the cluster + its water).
cd "$(dirname "$0")" || exit 1
while docker ps --format '{{.Image}}' | grep -q animate-pilot; do sleep 30; done
MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=7 -e MASK=maskC-frogs.png -v ai-stack_animate_models:/models \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond:/work" ai-stack/animate-pilot python animate_test.py vace tileC-frogs.png C-frogs-s7.mp4 \
  "a cluster of frogs sit on ivy pads, their throats pulse as they breathe, then one frog leaps forward into the water with a small splash and rings of ripples" >> run-moments.log 2>&1
echo "$(date +%H:%M) frogs done" >> run-moments.log
docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
