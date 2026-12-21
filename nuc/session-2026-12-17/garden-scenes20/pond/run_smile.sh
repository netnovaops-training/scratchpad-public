#!/bin/sh
# run_smile.sh - 12-17 Jason: "the alligator then smiles and goes under the water". Repaints only the gator's head
# area of paint-gator.png with a toothy grin (strength 0.55 keeps pose + light). 3 seeds; pick one by eye, then
# tighten_layers.py-style diff vs base -> gator-smile-layer.webp. Log: run-smile.log ("smile done").
cd "$(dirname "$0")" || exit 1
while docker ps --format '{{.Image}}' | grep -q animate-pilot; do sleep 20; done
for S in 21 22 23; do
  MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
    -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond:/work" -w /work ai-stack/animate-pilot python paint.py \
    inpaint paint-gator.png gator-smile-$S.png 1120 440 125 52 \
    "an alligator floating in the pond water, head above the surface, jaws slightly open in a sly toothy grin, teeth showing, same angle, realistic wildlife photo, afternoon light" 0.55 >> run-smile.log 2>&1
done
echo "smile done" >> run-smile.log
