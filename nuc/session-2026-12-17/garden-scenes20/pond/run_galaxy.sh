#!/bin/sh
# run_galaxy.sh - 12-18: 4 Milky Way skies (summer core arch, winter faint band, two more seeds); waits for bank2.
cd "$(dirname "$0")" || exit 1
until grep -q "bank2 done" run-bank2.log 2>/dev/null; do sleep 20; done
G() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python galaxy.py "$@" >> run-galaxy.log 2>&1; }
mkdir -p galaxy
G galaxy/summer-1.png 501 "summer, the bright galactic core arching low over the southern sky"
G galaxy/summer-2.png 502 "late summer, the Milky Way band rising steeply, Cygnus rift"
G galaxy/winter-1.png 503 "winter, a fainter Milky Way band through Orion and Auriga, bright winter stars"
G galaxy/autumn-1.png 504 "autumn, the Milky Way arching high overhead through Cassiopeia"
echo "galaxy done" >> run-galaxy.log
