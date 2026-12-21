#!/bin/sh
# run_ducks.sh - 12-17 Jason: "a herd of ducks on the back of the pond tending to their feathers and one shaking
# water off. There needs to be something going on in the back". Paints a small group of distant mallards into the far
# water of the summer still (ellipse 650,226 r200x34); 3 seeds -> ducks-<seed>.png; log run-ducks.log ("ducks done").
cd "$(dirname "$0")" || exit 1
while docker ps --format '{{.Image}}' | grep -q animate-pilot; do sleep 20; done
for S in 31 32 33; do
  MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
    -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond:/work" -w /work ai-stack/animate-pilot python paint.py \
    inpaint ivy-pond-summer.png ducks-$S.png 650 226 200 34 \
    "five small mallard ducks floating apart from each other on the far side of the calm pond, some preening their feathers, small in the distance, soft reflections, realistic wildlife photo, afternoon light" 1.0 >> run-ducks.log 2>&1
done
echo "ducks done" >> run-ducks.log
