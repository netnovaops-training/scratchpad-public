#!/bin/sh
# 12-19: after the general LayerDiffuse batch (tree-/shrub-/rock-/pebble-/grass-/ground-/hang-/overhang-): copy the new
# masters + .FAIL markers + items.json into the shared masters dir, build a fresh web library dir (library_build.py),
# and stage it on the NUC in ~/scene-library-stage-<time> (NOT live). Deploy after the contact sheet is reviewed:
#   ssh server@100.64.0.10 'cp -a ~/scene-library-stage-<time>/. ~/ai-art-src/scene-library/ && python3 ~/nuc-homelab/bin/build_ai_art.py'
#   then copy the *.json into /mnt/vault/media/ai-art/web/scene-library/ (build_ai_art copies images only).
L=D:/scratchpad/nuc/session-2026-12-18/layer
cd "$L" || exit 1
M=scene-masters-1219
for f in $(MSYS_NO_PATHCONV=1 docker exec imagine sh -c 'cd /models/layer/out && ls | grep -E "^(tree|shrub|rock|pebble|grass|ground|hang|overhang)-"'); do
  [ -f "$M/$f" ] || MSYS_NO_PATHCONV=1 docker cp "imagine:/models/layer/out/$f" "$L/$M/"
done
MSYS_NO_PATHCONV=1 docker cp imagine:/models/layer/out/items.json "$L/$M/items.json"
O=all-web-$(date +%H%M%S)   # fresh dir (a Windows-locked file in a reused dir made rm fail once)
/c/Python314/python.exe library_build.py "$M" "$O" || exit 1
ls "$O" | wc -l
S=scene-library-stage-$(date +%H%M)
tar cf - -C "$O" . | ssh server@100.64.0.10 "mkdir -p ~/$S && tar xf - -C ~/$S && ls ~/$S | wc -l && echo staged ~/$S"
