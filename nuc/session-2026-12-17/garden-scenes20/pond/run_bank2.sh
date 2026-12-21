#!/bin/sh
# run_bank2.sh - 12-18 Jason picked option 3 ("Both") + "Pickerelweed, Blue Flag Iris, and Creeping Jenny" + the grey
# stone path edge ("the sewer") becomes a small stone rill with Creeping Jenny trailing over it (animated later via
# water.png). Order per still: E3 rill strip on the left, E1 bank, E2 front. Base + the 5 season tree stills.
cd "$(dirname "$0")" || exit 1
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-bank2.log 2>&1; }
E3="95 600 135 280"; E1="360 540 310 280"; E2="720 760 230 90"
T=", natural pond edge, eye level, natural scale, realistic garden photo"
RILL="a narrow stone-edged rill of clear shallow water flowing toward the pond, golden-green creeping jenny trailing over the mossy stones$T"
SP="a pond bank of blue flag irises in bud, fresh rushes and golden-green creeping jenny spilling over the edge$T"
SU="a pond bank of purple pickerelweed spikes and blue flag irises in flower, rushes, golden-green creeping jenny trailing at the water's edge$T"
AU="a pond bank of pickerelweed and iris leaves turning gold and russet, brown seed heads, rushes, creeping jenny turning yellow at the edge$T"
mkdir -p bank2
one() { src=$1; out=$2; pr=$3; S=$4
  P inpaint "$src" bank2/$out-r.png $E3 "$RILL" 0.95; S=$(($4+1))
  P inpaint bank2/$out-r.png bank2/$out-1.png $E1 "$pr" 0.9; S=$(($4+2))
  P inpaint bank2/$out-1.png bank2/$out.png $E2 "$pr" 0.9; }
one web/ivy-pond/base.webp base "$SU" 401
one trees2/ivy-summer-a.png summer-a "$SU" 411
one trees2/ivy-summer-b.png summer-b "$SU" 421
one trees2/ivy-spring.png spring "$SP" 431
one trees2/ivy-autumn-a.png autumn-a "$AU" 441
one trees2/ivy-autumn-b.png autumn-b "$AU" 451
echo "bank2 done" >> run-bank2.log
