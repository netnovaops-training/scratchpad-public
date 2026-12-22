#!/bin/sh
# import.sh (2026-12-22): beets move-import of the one leftover song (singleton, config-move.yaml: move, write, quiet).
F="/music/Jason's Music/Gorillaz/Albums/2002 - G-Sides/19-2000 (The Wiseguys House Of Wisdom Remix).mp3"
beet -c /config/config-move.yaml import -s -l /config/import-move-2026-12-22.log "$F" 2>&1 | tail -5
echo "== in library:"
beet -c /config/config-move.yaml ls -f '$title | $format $bitrate | $path' 'title:Wiseguys'
echo "== still in Jason's Music:"; ls "/music/Jason's Music/Gorillaz/Albums/2002 - G-Sides/"
