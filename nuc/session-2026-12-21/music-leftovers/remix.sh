#!/bin/sh
# remix.sh (2026-12-22): the Gorillaz "19-2000 (The Wiseguys House Of Wisdom Remix)" leftover is a 320 kbps MP3
# named .flac. Rename it to .mp3 in place (same share), show its tags. Import is a separate step.
set -e
J="/music/Jason's Music/Gorillaz/Albums/2002 - G-Sides"
S="$J/19-2000 (The Wiseguys House Of Wisdom Remix).flac"
D="$J/19-2000 (The Wiseguys House Of Wisdom Remix).mp3"
[ -e "$D" ] || mv -n "$S" "$D"
python3 - "$D" <<'PY'
import sys
from mutagen.easyid3 import EasyID3
from mutagen.mp3 import MP3
t = EasyID3(sys.argv[1]); a = MP3(sys.argv[1]).info
print({k: t.get(k) for k in ("artist", "albumartist", "title", "album", "date", "tracknumber")}, int(a.bitrate / 1000), "kbps", round(a.length), "s")
PY
