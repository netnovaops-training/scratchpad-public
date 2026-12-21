#!/bin/sh
# run_meadow_props.sh - 12-18 Jason: "a swing in it for the day and a treehouse in the night". Painted alone on plain
# white (clean key, same as the tree), 3 takes each; cut out and hung in the meadow oak (swing sways by day, the
# treehouse window glows at night).
cd "$(dirname "$0")" || exit 1
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-meadow-props.log 2>&1; }
T="isolated on a plain pure white background, whole object in frame, centred, realistic photo"
SW="a simple old wooden plank tree swing hanging from two long straight ropes, front view, $T"
TH="a small rustic weathered wooden treehouse with a little square window and a short ladder, side view, $T"
mkdir -p trees/plain
for S in 701 702 703; do P plain web/meadow/base.webp trees/plain/swing-$S.png "$SW" 768 1152; done
for S in 801 802 803; do P plain web/meadow/base.webp trees/plain/treehouse-$S.png "$TH"; done
echo "props done" >> run-meadow-props.log
