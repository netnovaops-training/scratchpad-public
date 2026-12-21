#!/bin/sh
# run_trees.sh - 12-17 Jason: magnolia (pond / swamp / countryside / mountains) and cherry (cities / fields) blossom
# trees, a clump of tall pussy willows by water, and "different color foliage during the rest of the growing year with
# a few variations". Spring = inpaint on the summer still; summer x2 and autumn x2 = the SAME tree repainted at 0.6
# strength from the spring picture (shape kept, leaves changed). Waits for the frog clip.
cd "$(dirname "$0")" || exit 1
until grep -q "frogs done" run-moments.log 2>/dev/null; do sleep 30; done
while docker ps --format '{{.Image}}' | grep -q animate-pilot; do sleep 30; done
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-trees.log 2>&1; }
M="270 120 190 115"; W="1395 215 120 95"; C="1180 240 190 95"      # ellipses: cx cy rx ry (full-image px)
MG="a large magnolia tree in full spring bloom, big cream and pink cupped flowers on bare grey branches, realistic photo"
WL="a clump of tall pussy willow shrubs with silver-grey fuzzy catkins at the water's edge, realistic photo"
mkdir -p trees
S=41; P inpaint ivy-pond-summer.png trees/ivy-spring0.png $M "$MG" 0.95
S=42; P inpaint trees/ivy-spring0.png trees/ivy-spring.png $W "$WL" 0.95
for v in "summer-a 51 thick glossy dark green leaves" "summer-b 52 fresh light green leaves" \
         "autumn-a 61 golden yellow and brown autumn leaves" "autumn-b 62 rust orange and red autumn leaves"; do
  set -- $v; n=$1; S=$2; shift 2; L="$*"
  P inpaint trees/ivy-spring.png trees/ivy-$n-0.png $M "the same magnolia tree now covered in $L, no flowers, realistic photo" 0.6
  P inpaint trees/ivy-$n-0.png trees/ivy-$n.png $W "the same tall willow shrubs at the water's edge with $L, realistic photo" 0.6
done
S=71; P inpaint ../out/meadow-summer.webp trees/meadow-spring.png $C "a cluster of three cherry trees in full pink blossom on the far side of the meadow, realistic photo" 0.95
for v in "summer-a 81 dense dark green leaves" "summer-b 82 bright green leaves" \
         "autumn-a 91 orange and crimson autumn leaves" "autumn-b 92 deep red and bronze autumn leaves"; do
  set -- $v; n=$1; S=$2; shift 2; L="$*"
  P inpaint trees/meadow-spring.png trees/meadow-$n.png $C "the same three cherry trees now covered in $L, no blossom, realistic photo" 0.6
done
docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
echo "trees done" >> run-trees.log
