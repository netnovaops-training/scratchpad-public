#!/bin/sh
# 12-18: copy the scene-* masters + items.json out of the imagine container, build the web library, send it to the worktree
D=D:/scratchpad/nuc/session-2026-12-18/layer
mkdir -p scene-masters
for f in $(MSYS_NO_PATHCONV=1 docker exec imagine sh -c 'cd /models/layer/out && ls | grep "^scene-"'); do
  [ -f "scene-masters/$f" ] || MSYS_NO_PATHCONV=1 docker cp "imagine:/models/layer/out/$f" "$D/scene-masters/"
done
MSYS_NO_PATHCONV=1 docker cp imagine:/models/layer/out/items.json "$D/scene-masters/items.json"
O=scene-web-$(date +%H%M%S)  # fresh dir: a Windows-locked file in a reused dir made rm fail and the build skip
/c/Python314/python.exe library_build.py scene-masters $O || exit 1
tar cf - -C $O . | ssh server@100.64.0.10 'mkdir -p ~/afk-wt-1218/living/library && tar xf - -C ~/afk-wt-1218/living/library && ls ~/afk-wt-1218/living/library | wc -l'
