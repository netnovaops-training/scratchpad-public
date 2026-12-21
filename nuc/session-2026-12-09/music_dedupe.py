"""Remove duplicate songs from the NEW music library (beets, ~/music-sort/library.db), 2026-12-09.

Jason's choices (12-09):
- Keep the best quality: FLAC first, then the highest bitrate; on a tie, the copy inside an album
  (not a loose single), then the lowest id.
- A duplicate = same MusicBrainz recording ID AND length within 3 s (live/remix versions differ in length
  and recording, so they are never removed). Songs with no recording ID are never touched.
- Extras are MOVED (not deleted) to /music/to-delete-2027-01-08/duplicates/<path under /music/Library>,
  held 30 days. The original source folders are never touched; only copies made by the sort.

Usage (on the NUC):
  python3 -I music_dedupe.py plan DB_PATH            -> writes dedupe-plan.tsv next to the DB, prints counts
  then apply with music_dedupe_apply.sh (moves the files in the container, then `beet remove` without -d)
"""
import os
import sqlite3
import sys
from collections import defaultdict

TOL = 3.0
RANK = {"FLAC": 0, "ALAC": 0, "WAV": 1, "AIFF": 1}


def quality_key(row):
    """Lower sorts first = better copy."""
    _id, _rec, _len, fmt, bitrate, album_id, _path = row
    return (RANK.get(fmt or "", 2), -(bitrate or 0), 0 if album_id else 1, _id)


def plan(db):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute(
        "select id, mb_trackid, length, format, bitrate, album_id, path from items where mb_trackid != ''"
    ).fetchall()
    groups = defaultdict(list)
    for r in rows:
        groups[r[1]].append(r)
    drops = []  # (drop_id, keep_id, drop_path)
    for items in groups.values():
        if len(items) < 2:
            continue
        kept = []
        for r in sorted(items, key=quality_key):
            match = next((k for k in kept if abs((k[2] or 0) - (r[2] or 0)) <= TOL), None)
            if match is None:
                kept.append(r)
            else:
                drops.append((r[0], match[0], r[6]))
    out = os.path.join(os.path.dirname(os.path.abspath(db)), "dedupe-plan.tsv")
    with open(out, "w", encoding="utf-8") as f:
        for d, k, p in drops:
            path = p.decode("utf-8", "surrogateescape") if isinstance(p, bytes) else p
            f.write(f"{d}\t{k}\t{path}\n")
    total = con.execute("select count(*) from items").fetchone()[0]
    album_hit = sum(1 for d, _k, _p in drops
                    if con.execute("select album_id from items where id=?", (d,)).fetchone()[0])
    print(f"tracks {total} | duplicates to move {len(drops)} | of those inside an album {album_hit} | "
          f"left after {total - len(drops)} | plan {out}")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "plan":
        sys.exit(__doc__)
    plan(sys.argv[2])
