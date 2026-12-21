cd D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-bank2.log 2>&1; }
E1="360 540 310 280"; E2="720 760 230 90"
AU="autumn pond bank: pickerelweed and iris leaves turned gold, orange and russet brown, dry brown seed heads, faded rushes, yellow creeping jenny, the same plants in the same places, natural pond edge, eye level, realistic garden photo"
for n in autumn-a autumn-b; do S=631; P inpaint bank3/$n-c.png bank3/$n-1.png $E1 "$AU" 0.68; S=632; P inpaint bank3/$n-1.png bank3/$n.png $E2 "$AU" 0.68; done
