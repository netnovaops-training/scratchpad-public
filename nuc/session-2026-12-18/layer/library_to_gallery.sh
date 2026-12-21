#!/bin/sh
# 12-19 Jason "I don't see in the gallery": the scene library lived only in the PC imagine container. This copies new
# masters out (skips ones already here), builds 512 px web copies (library_build.py) and sends them to the NUC's
# ~/ai-art-src/scene-library, then rebuilds the AI Art page. Re-runnable; hourly while the redraw runs.
export MSYS_NO_PATHCONV=1
D=D:/scratchpad/nuc/session-2026-12-18/layer; cd "$D" || exit 1
mkdir -p masters
for f in $(docker exec imagine sh -c 'cd /models/layer/out && ls | grep "\.webp$"'); do
  [ -f "masters/$f" ] || docker cp "imagine:/models/layer/out/$f" "$D/masters/"
done
docker cp imagine:/models/layer/out/items.json "$D/masters/items.json"
rm -rf gallery-web && /c/Python314/python.exe library_build.py masters gallery-web >/dev/null || exit 1
n=$(ls gallery-web/*.webp 2>/dev/null | wc -l)
tar cf - -C gallery-web --exclude='*.json' . | ssh server@100.64.0.10 'tar xf - -C ~/ai-art-src/scene-library && python3 ~/nuc-homelab/bin/build_ai_art.py | grep -i scene'
echo "$(date '+%F %T') scene library -> gallery: $n web copies"
