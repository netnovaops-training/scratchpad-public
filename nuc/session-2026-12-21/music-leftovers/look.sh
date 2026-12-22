#!/bin/sh
# look.sh (2026-12-22): the two leftover Gorillaz G-Sides FLACs in "Jason's Music" vs the beets library (read-only).
F='$artist | $album | $title | $format $bitrate | $path'
for t in "19-2000" "Latin Simone"; do echo "== $t"; beet -c /config/config-move.yaml ls -f "$F" "title:$t"; done
echo "== folder"; ls -la "/music/Jason's Music/Gorillaz/Albums/2002 - G-Sides/"
