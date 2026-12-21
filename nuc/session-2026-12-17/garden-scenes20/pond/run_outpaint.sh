#!/bin/sh
# run_outpaint.sh - 12-18 taller sky for ivy-pond (Jason: "AI repaint a taller sky"): 256 px of new sky above the
# summer still (3 seeds) and the snow still (1 seed). Outputs sky/*.png; the page shows only the band (-band.png).
cd "$(dirname "$0")" || exit 1
mkdir -p sky
run() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED="$1" -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond:/work" -w /work ai-stack/animate-pilot python paint.py outpaint "$2" "$3" 256 "$4" >> run-outpaint.log 2>&1; }
P="tall trees and a wide open summer sky above a ivy pond, soft blue sky with a few thin high clouds, the tops of the trees continue upward, same light and colour, realistic photo, wide angle"
W="snow covered tall trees and a wide pale winter sky above a frozen pond, soft grey blue sky, the tops of the trees continue upward, same light and colour, realistic photo, wide angle"
for s in 11 23 37; do run $s base-live.png sky/summer-$s.png "$P"; done
run 11 winter-live.png sky/winter-11.png "$W"
tail -4 run-outpaint.log
