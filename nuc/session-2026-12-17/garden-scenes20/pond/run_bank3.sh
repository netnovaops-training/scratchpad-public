#!/bin/sh
# run_bank3.sh - 12-18 Jason "give me all three previews": the lake's left bank three ways (summer base only).
#  A = pond-bank plants; B = plain grassy bank (his flower photos go on it); C = A + his photos (composite, no GPU).
cd "$(dirname "$0")" || exit 1
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-bank.log 2>&1; }
E1="330 540 330 290"; E2="720 760 230 90"
T=", growing along the grassy edge of a natural pond, eye level, natural scale, realistic garden photo"
SU="a pond bank planted with purple pickerelweed spikes, blue and yellow flag irises and tall green rushes$T"
GR="a plain natural pond bank of short green grass with a few low rushes at the water's edge, no flowers, eye level, realistic garden photo"
mkdir -p bank
S=221; P inpaint web/ivy-pond/base.webp bank/A-1.png $E1 "$SU" 0.9; S=222; P inpaint bank/A-1.png bank/A.png $E2 "$SU" 0.9
S=301; P inpaint web/ivy-pond/base.webp bank/B-1.png $E1 "$GR" 0.9; S=302; P inpaint bank/B-1.png bank/B.png $E2 "$GR" 0.9
echo "bank3 done" >> run-bank.log
