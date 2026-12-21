"""music_nocover_ids.py (2026-12-19): list beets item ids whose file has NO embedded cover picture.

Reads the file headers directly (mediafile, same library beets uses), so it is right even before Navidrome rescans.
Runs inside music-sort:2026-12-19:
  docker run --rm --entrypoint python3 -v nas_music_relay:/music -v ~/music-sort:/config:ro \
    -v ~/music-fix-1219:/work music-sort:2026-12-19 /work/music_nocover_ids.py /work/nocover-ids
Output: one id per line. Unreadable files are counted and listed in <out>.unreadable (never touched).
"""
import sqlite3
import sys

from mediafile import MediaFile

db = sqlite3.connect("file:/config/library.db?mode=ro", uri=True)
ids, bad, n = [], [], 0
for i, p in db.execute("select id, path from items"):
    p = p.decode() if isinstance(p, bytes) else p
    if not p.startswith("/"):
        p = "/music/Library/" + p          # beets stores paths relative to the library directory
    n += 1
    try:
        if not MediaFile(p).images:
            ids.append(i)
    except Exception as e:                 # noqa: BLE001 - report and move on, never fail the whole run
        bad.append(f"{i}\t{type(e).__name__}")
open(sys.argv[1], "w").write("".join(f"{i}\n" for i in ids))
open(sys.argv[1] + ".unreadable", "w").write("\n".join(bad))
print("songs", n, "| no cover", len(ids), "| unreadable", len(bad))
