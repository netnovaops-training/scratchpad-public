#!/bin/sh
# run_pond.sh - Garden Live 2/7 (12-17): VACE pond variants on ivy-pond-summer, 2 water tiles x 6 weathers.
# Usage: sh run_pond.sh SEED   (writes A-<variant>-s<SEED>.mp4 / B-... ; logs run-pond-s<SEED>.log)
cd "$(dirname "$0")" || exit 1
SEED=${1:-7}
while docker ps --format '{{.Image}}' | grep -q animate-pilot; do sleep 30; done
for v in calm breeze sparkle clouds rain wind; do
  case $v in
    calm)    P="calm still pond water, tiny insects touch the surface making small expanding ripple rings, reflections steady";;
    breeze)  P="a light breeze sends soft ripple bands drifting slowly across the pond surface, reflections shimmer";;
    sparkle) P="bright sunlight glints and sparkles dance on the gently moving pond water";;
    clouds)  P="soft white cloud reflections drift slowly across the still pond surface";;
    rain)    P="light rain falling on the pond, many raindrops make small ripple rings across the water surface";;
    wind)    P="wind gusts ruffle the pond into small choppy waves, ivy pads bob and rock";;
  esac
  for t in A B; do
    [ -f "$t-$v-s$SEED.mp4" ] && continue
    MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$SEED -v ai-stack_animate_models:/models \
      -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond:/work" ai-stack/animate-pilot \
      python animate_test.py vace tile$t.png $t-$v-s$SEED.mp4 "$P" >> run-pond-s$SEED.log 2>&1
    echo "$(date +%H:%M) $t $v done" >> run-pond-s$SEED.log
  done
done
docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
# 7th clip (Jason 12-17: "a spinning ivy that slowly turns"): only the pink ivy at full-image x1360 y680 may move.
if [ ! -f C-lilyturn-s$SEED.mp4 ]; then
  MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$SEED -e MASK=maskC-ivy.png -v ai-stack_animate_models:/models \
    -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond:/work" ai-stack/animate-pilot \
    python animate_test.py vace tileC.png C-lilyturn-s$SEED.mp4 "a single water ivy flower floating on the pond slowly turns and rotates in place on the calm water" >> run-pond-s$SEED.log 2>&1
  echo "$(date +%H:%M) C lilyturn done" >> run-pond-s$SEED.log
  docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
fi
