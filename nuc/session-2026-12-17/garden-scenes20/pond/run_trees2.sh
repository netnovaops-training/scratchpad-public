#!/bin/sh
# run_trees2.sh - 12-18 redo of run_trees.sh (Jason: "do 3": fold tree variants into ivy-pond + meadow).
# The 12-17 set failed review (trees-sheet.png): magnolia drawn as a giant close-up flower floating in the sky,
# summer/autumn at 0.6 strength stayed pink, meadow variants painted on the old still (no treehouse oak).
# Fixes: smaller ellipses sitting on the far bank, "small distant whole tree with trunk" prompts, leaf changes at
# 0.85, meadow painted on the live web/meadow/base.webp. Output trees2/ (review before use).
cd "$(dirname "$0")" || exit 1
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-trees2.log 2>&1; }
M="235 118 105 92"; W="1395 225 110 80"; C="1180 238 175 70"
FAR="seen from far away across the water, whole tree with trunk and full canopy, small in the frame, natural scale, realistic landscape photo"
mkdir -p trees2
S=141; P inpaint web/ivy-pond/base.webp trees2/ivy-spring0.png $M "a small magnolia tree in full spring bloom with pale pink flowers standing on the far bank, $FAR" 0.95
S=142; P inpaint trees2/ivy-spring0.png trees2/ivy-spring.png $W "a clump of pussy willow shrubs with silver-grey catkins at the water's edge, distant, realistic landscape photo" 0.95
for v in "summer-a 151 thick dark green leaves" "summer-b 152 fresh light green leaves" \
         "autumn-a 161 golden yellow autumn leaves" "autumn-b 162 rust orange and red autumn leaves"; do
  set -- $v; n=$1; S=$2; shift 2; L="$*"
  P inpaint trees2/ivy-spring.png trees2/ivy-$n-0.png $M "the same small tree on the far bank now fully covered in $L, no flowers, no pink, $FAR" 0.85
  P inpaint trees2/ivy-$n-0.png trees2/ivy-$n.png $W "the same willow shrubs at the water's edge with $L, distant, realistic landscape photo" 0.85
done
S=171; P inpaint web/meadow/base.webp trees2/meadow-spring.png $C "three small cherry trees in pink blossom standing at the far edge of the meadow on the horizon, trunks visible, seen from far away, natural scale, realistic landscape photo" 0.95
for v in "summer-a 181 dense dark green leaves" "summer-b 182 bright green leaves" \
         "autumn-a 191 orange and crimson autumn leaves" "autumn-b 192 deep red and bronze autumn leaves"; do
  set -- $v; n=$1; S=$2; shift 2; L="$*"
  P inpaint trees2/meadow-spring.png trees2/meadow-$n.png $C "the same three small trees at the far edge of the meadow now covered in $L, no blossom, no pink, trunks visible, seen from far away, realistic landscape photo" 0.85
done
echo "trees2 done" >> run-trees2.log
