#!/bin/sh
# check.sh (2026-12-22): Latin Simone leftover vs Library copy (size + audio md5), and the remix's tags. Read-only.
J="/music/Jason's Music/Gorillaz/Albums/2002 - G-Sides"
L="/music/Library/Singles/Gorillaz/Latin Simone (Que pasa contigo).flac"
python3 - "$J/Latin Simone (Que Pasa Contigo).flac" "$L" "$J/19-2000 (The Wiseguys House Of Wisdom Remix).flac" <<'PY'
import sys
from mutagen.flac import FLAC
a, b, r = sys.argv[1:4]
fa, fb = FLAC(a), FLAC(b)
print("latin simone audio md5 same:", fa.info.md5_signature == fb.info.md5_signature, "| lengths", round(fa.info.length, 1), round(fb.info.length, 1))
fr = FLAC(r)
print("remix tags:", {k: fr.get(k) for k in ("artist", "albumartist", "title", "album", "date")})
PY
