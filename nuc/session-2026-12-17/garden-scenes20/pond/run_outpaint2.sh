#!/bin/sh
# run_outpaint2.sh - 12-18 taller sky, take 2: the photo's own sky repainted with the new one (skypack), so no seam.
cd "$(dirname "$0")" || exit 1
run() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED="$1" -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond:/work" -w /work ai-stack/animate-pilot python paint.py outpaint "$2" "$3" 256 "$4" skypack-live.png >> run-outpaint.log 2>&1; }
P="open summer sky above the treeline of a ivy pond, pale hazy blue near the horizon fading to clear soft blue higher up, a few faint white wisps, the treetops continue naturally, realistic photo, wide angle"
W="open pale winter sky above bare snowy trees around a frozen pond, soft grey blue, light haze near the horizon, the bare treetops continue naturally, realistic photo, wide angle"
for s in 11 41; do run $s base-live.png sky/summer2-$s.png "$P"; done
run 11 winter-live.png sky/winter2-11.png "$W"
