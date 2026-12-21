"""Read-only inventory of media files tracked in git repos.

Ticket P2-BAK-media-out-repos-d-working-copy, Plan step 1: "List media files
tracked in each repo with sizes (read-only)". Changes nothing: it only runs
`git ls-files` and stats the working-tree files.

Usage:
    py -3 -I D:\\scratchpad\\tools\\media_inventory.py [--out DIR] REPO [REPO ...]

Writes <out>/media-inventory-YYYY-MM-DD.json (every media file: repo, path,
bytes) and prints one summary line per repo (count, MB, top 3 extensions).

Outcome notes:
- 2026-12-09 first run (autopilot): sizes come from the working tree, not from
  git objects, so a file deleted locally but still tracked is counted as 0 B and
  flagged "missing". History size (old blobs) is NOT measured here; that needs
  `git count-objects`/filter-repo analysis and only matters for step 4.
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
from collections import Counter

# Extensions treated as media. Fonts/PDF/APK are left out on purpose: they are
# build assets or documents, not the photos/video/audio Jason asked to move.
MEDIA_EXT = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif", ".heic", ".bmp", ".tif",
    ".tiff", ".svg", ".ico", ".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v",
    ".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".opus",
}


def tracked_media(repo):
    """Return [(path, bytes, missing)] for media files git tracks in `repo`."""
    out = subprocess.run(
        ["git", "-C", repo, "ls-files", "-z"],
        capture_output=True, check=True,
    ).stdout.decode("utf-8", "replace")
    rows = []
    for rel in filter(None, out.split("\0")):
        if os.path.splitext(rel)[1].lower() not in MEDIA_EXT:
            continue
        full = os.path.join(repo, rel)
        try:
            rows.append((rel, os.path.getsize(full), False))
        except OSError:
            rows.append((rel, 0, True))
    return rows


def main():
    """Inventory each repo, write the JSON report, print a summary."""
    ap = argparse.ArgumentParser()
    ap.add_argument("repos", nargs="+")
    ap.add_argument("--out", default=r"D:\scratchpad\audit\media-inventory")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    report = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "repos": {}}
    for repo in a.repos:
        try:
            rows = tracked_media(repo)
        except subprocess.CalledProcessError as e:
            print(f"{repo}: git error {e.returncode}")
            continue
        total = sum(r[1] for r in rows)
        exts = Counter(os.path.splitext(r[0])[1].lower() for r in rows)
        report["repos"][repo] = {
            "count": len(rows), "bytes": total,
            "missing": sum(1 for r in rows if r[2]),
            "files": [{"path": p, "bytes": b, "missing": m} for p, b, m in
                      sorted(rows, key=lambda r: -r[1])],
        }
        top = ", ".join(f"{e} {n}" for e, n in exts.most_common(3))
        print(f"{repo}: {len(rows)} files, {total / 1e6:.1f} MB ({top})")
    path = os.path.join(a.out, f"media-inventory-{datetime.date.today()}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    print("report:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
