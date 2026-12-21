#!/bin/sh
# run_meadow_hawthorn.sh - 12-18: waits for the oak/willow run, then paints 3 hawthorn takes (same ellipse/helper).
cd "$(dirname "$0")" || exit 1
until grep -q "meadow tree done" run-meadow-tree.log 2>/dev/null; do sleep 15; done
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-meadow-tree.log 2>&1; }
E="801 150 215 125"
HAW="a single old hawthorn tree standing alone on the far edge of the meadow, dense rounded dark green crown, short twisted trunk, realistic photo"
for S in 301 302 303; do P inpaint web/meadow/base.webp trees/meadow-hawthorn-$S.png $E "$HAW" 0.95; done
echo "meadow hawthorn done" >> run-meadow-tree.log
