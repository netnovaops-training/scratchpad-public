#!/bin/sh
# run_meadow_tree.sh - 12-18 Jason: the meadow tree "has too much white in the dark ... replace it and put an oak or
# willow". The old tree's canopy has pale sky gaps that glow at night. Repaint the lone tree (ellipse over it) as an
# oak (3 seeds) and a weeping willow (3 seeds) on the summer still; Jason picks one, then the sky mask is rebuilt from
# the new picture (refine_sky.py) so no daytime sky is left inside the crown.
cd "$(dirname "$0")" || exit 1
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-meadow-tree.log 2>&1; }
E="801 150 215 125"                      # cx cy rx ry over the lone tree (full-image px, 1536x832)
OAK="a single huge old English oak tree standing alone on the far edge of the meadow, broad dense dark green crown with no gaps, thick gnarled trunk, realistic photo"
WIL="a single large weeping willow tree standing alone on the far edge of the meadow, dense curtain of long hanging green branches sweeping down to the grass, realistic photo"
mkdir -p trees
for S in 101 102 103; do P inpaint web/meadow/base.webp trees/meadow-oak-$S.png $E "$OAK" 0.95; done
for S in 201 202 203; do P inpaint web/meadow/base.webp trees/meadow-willow-$S.png $E "$WIL" 0.95; done
echo "meadow tree done" >> run-meadow-tree.log
