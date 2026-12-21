#!/bin/sh
# run_moments.sh - Garden Live 2b (12-17): turtle breathing (C tile, painted turtle still) and the alligator rising and
# sinking (B tile: frame 0 and 48 = plain water, frame 24 = the painted gator, VACE fills the rise/sink + long ripples).
cd "$(dirname "$0")" || exit 1
until grep -q "paint2 done" run-paint2.log 2>/dev/null; do sleep 30; done
while docker ps --format '{{.Image}}' | grep -q animate-pilot; do sleep 30; done
V() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=7 "$@"; }
W="D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond"
[ -f C-turtle-s7.mp4 ] || V -e MASK=maskC-turtle.png -v ai-stack_animate_models:/models -v "$W:/work" ai-stack/animate-pilot \
  python animate_test.py vace tileC-turtle.png C-turtle-s7.mp4 "a small turtle on a ivy pad slowly raises its head, breathes and blinks, tiny ripples spread around the pad" >> run-moments.log 2>&1
echo "$(date +%H:%M) turtle done" >> run-moments.log
[ -f B-gator-s7.mp4 ] || V -e MASK=maskB-gator.png -e VKEYS=24:tileB-gatorkey.png -v ai-stack_animate_models:/models -v "$W:/work" ai-stack/animate-pilot \
  python animate_test.py vace tileB.png B-gator-s7.mp4 "an alligator slowly rises from the calm pond until its eyes and snout are above the surface, then sinks back down, long ripples spread out and fade" >> run-moments.log 2>&1
echo "$(date +%H:%M) gator done" >> run-moments.log
docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
