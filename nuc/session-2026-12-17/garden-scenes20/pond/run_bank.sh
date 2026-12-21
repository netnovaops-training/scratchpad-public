#!/bin/sh
# run_bank.sh - 12-18 Jason: the big white flowers on the lake's left bank "don't fit or belong"; answer: pond-bank
# plants painted in (plus a few of his own flower photos later, P3 flower ticket). Repaints the bank of the summer
# base and each season tree still (trees2/) with plants that grow by ponds, per season. Two ellipses cover the bank
# (paint.py works in a 768 px box). Output bank/ for review; nothing goes live from here.
cd "$(dirname "$0")" || exit 1
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-bank.log 2>&1; }
E1="330 540 330 290"; E2="720 760 230 90"
T=", growing thickly along the grassy edge of a natural pond, eye level, natural scale, realistic garden photo"
SP="a pond bank planted with yellow flag irises, golden marsh marigolds and fresh green rushes$T"
SU="a pond bank planted with purple pickerelweed spikes, blue and yellow flag irises and tall green rushes$T"
AU="a pond bank of tall rushes and reeds turning gold and russet, seed heads and a few late purple asters$T"
mkdir -p bank
one() { src=$1; out=$2; pr=$3; S=$4; P inpaint "$src" bank/$out-1.png $E1 "$pr" 0.9; S=$(($4+1)); P inpaint bank/$out-1.png bank/$out.png $E2 "$pr" 0.9; }
one web/ivy-pond/base.webp base "$SU" 201
one trees2/ivy-spring.png spring "$SP" 211
one trees2/ivy-summer-a.png summer-a "$SU" 221
one trees2/ivy-summer-b.png summer-b "$SU" 231
one trees2/ivy-autumn-a.png autumn-a "$AU" 241
one trees2/ivy-autumn-b.png autumn-b "$AU" 251
echo "bank done" >> run-bank.log
