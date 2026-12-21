#!/bin/sh
# run_meadow_plain.sh - 12-18 Jason: "high contrast background so the cutting can be removed", "the base is not long
# enough". Lone trees painted on plain white (clean key), with a long clear trunk under a high crown. 4 oaks, 2
# hawthorns, 2 field maples (trees that belong in a poppy meadow); cutout_tree.py places the one Jason picks.
cd "$(dirname "$0")" || exit 1
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-meadow-plain.log 2>&1; }
T="isolated on a plain pure white background, the whole tree from the roots to the top of the crown in frame, centred, side view, realistic photo"
OAK="a single mature English oak tree with a long tall thick trunk and a broad dense dark green crown held high above the ground, $T"
HAW="a single old hawthorn tree with a long clear twisted trunk and a dense rounded dark green crown, $T"
MAP="a single field maple tree with a long straight trunk and a dense rounded dark green crown, $T"
mkdir -p trees/plain
for S in 401 402 403 404; do P plain web/meadow/base.webp trees/plain/oak-$S.png "$OAK"; done
for S in 501 502; do P plain web/meadow/base.webp trees/plain/hawthorn-$S.png "$HAW"; done
for S in 601 602; do P plain web/meadow/base.webp trees/plain/maple-$S.png "$MAP"; done
echo "plain trees done" >> run-meadow-plain.log
