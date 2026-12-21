#!/bin/sh
# run_sky.sh - Garden Live sky (12-17): depth + sky/far masks for all 20 scenes, then cloud + moon sprites (GPU).
cd "$(dirname "$0")" || exit 1
while docker ps --format '{{.Image}}' | grep -q animate-pilot; do sleep 30; done
D="D:/scratchpad/nuc/session-2026-12-17/garden-scenes20"
MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e HF_HOME=/models/hf -v ai-stack_animate_models:/models \
  -v "$D/out:/scenes:ro" -v "$D/pond:/work" -w /work ai-stack/animate-pilot python sky_assets.py depth /scenes /work/depth
MSYS_NO_PATHCONV=1 docker run --rm --gpus all -v ai-stack_imagine_models:/imodels:ro \
  -v "$D/pond:/work" -w /work ai-stack/animate-pilot python sky_assets.py clouds /work/clouds
docker run --rm --privileged alpine sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"
