#!/bin/sh
# run_paint2.sh - 12-17 redo: frog cluster (first try = 1 small frog) and a stronger snow edition (0.45 / 0.60 too summery).
cd "$(dirname "$0")" || exit 1
until grep -q "cloud / moon sprites" run-sky.log 2>/dev/null; do sleep 30; done
while docker ps --format '{{.Image}}' | grep -q animate-pilot; do sleep 30; done
run() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond:/work" -w /work ai-stack/animate-pilot python paint.py "$@" >> run-paint2.log 2>&1; }
for S in 11 12; do
  run inpaint ivy-pond-summer.png paint-frogs-$S.png 1300 645 200 75 "a big cluster of ten green bullfrogs crowded together side by side on the ivy pads at the pond edge, many frogs, realistic wildlife photo, natural light" 1.0
done
S=7; run snow ivy-pond-summer.png snow-072.png "the same pond in deep winter, thick snow on the ground, reeds and tree branches, bare brown trees, the pond frozen with grey ice and snow patches, no flowers, overcast cold light, realistic photo" 0.72
docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
echo paint2 done >> run-paint2.log
