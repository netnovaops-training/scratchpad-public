#!/bin/sh
# run_paint.sh - Garden Live 2b + 6 (12-17): paint frogs / alligator / turtle (inpaint) and 2 snow editions (img2img)
# onto ivy-pond-summer with RealVisXL v5. Waits until no other animate-pilot job holds the GPU.
cd "$(dirname "$0")" || exit 1
while docker ps --format '{{.Image}}' | grep -q animate-pilot; do sleep 30; done
run() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond:/work" -w /work ai-stack/animate-pilot python paint.py "$@" >> run-paint.log 2>&1; }
run inpaint ivy-pond-summer.png paint-frogs.png 1310 640 150 55 "a cluster of eight small green pond frogs sitting together on the ivy pads, realistic photo, natural light"
run inpaint ivy-pond-summer.png paint-gator.png 1120 440 110 35 "an alligator head low in the pond water, only eyes and snout above the calm surface, realistic photo"
run inpaint ivy-pond-summer.png paint-turtle.png 1160 515 55 32 "a small pond turtle sitting on a ivy pad, realistic photo"
run snow ivy-pond-summer.png snow-045.png "the same ivy pond in winter, fresh snow covering the tops of the trees, reeds, banks and ivy pads, pond partly frozen dark ice, cold blue light, realistic photo" 0.45
run snow ivy-pond-summer.png snow-060.png "the same ivy pond in winter, fresh snow covering the tops of the trees, reeds, banks and ivy pads, pond partly frozen dark ice, cold blue light, realistic photo" 0.60
docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
tail -5 run-paint.log
