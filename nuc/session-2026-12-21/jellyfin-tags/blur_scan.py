"""blur_scan.py (2026-12-21): score every library image for "big blur you can't make out" (Jason: "those can start by
going into a review for delete").

Sharpness = variance of a Laplacian (edge) filter on the picture shrunk to 512 px, grey. Low = blurry / no detail.
Also counts the tagger's confident tags (RAM++ score >= 0.6, tags.db): a blurry picture with almost no tags is one the
tagger could not make out either. The review tab sorts by sharpness, lowest first; Jason ticks what to delete.
Read-only. Output M:\\photo-convert\\blur-scores.csv (sha256, path, sharp, tags). Resumes where it stopped.
Usage: python -I blur_scan.py
"""
import csv, os, sqlite3, sys

import numpy as np
from PIL import Image, ImageFilter, ImageOps

DB = r"D:\tools\stag\tags.db"
OUT = r"M:\photo-convert\blur-scores.csv"
LAP = ImageFilter.Kernel((3, 3), (0, 1, 0, 1, -4, 1, 0, 1, 0), scale=1, offset=128)


def resolve(path):
    if os.path.exists(path):
        return path
    stem = os.path.splitext(path)[0]
    return stem + ".webp" if os.path.exists(stem + ".webp") else None


def sharp(path):
    with Image.open(path) as im:
        im.draft("L", (1024, 1024))
        im = ImageOps.exif_transpose(im).convert("L")
        im.thumbnail((512, 512))
        a = np.asarray(im.filter(LAP), dtype=np.float32)
        return float(a.var())


def main():
    c = sqlite3.connect(DB)
    rows = c.execute("""select f.sha256, f.path, (select count(*) from tags t where t.sha256=f.sha256
                        and t.model like 'ram%' and t.score>=0.6) from files f where f.kind='image'""").fetchall()
    c.close()
    done = set()
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8", newline="") as f:
            done = {r["sha256"] for r in csv.DictReader(f)}
    todo = [r for r in rows if r[0] not in done]
    print("to scan", len(todo), flush=True)
    new = not os.path.exists(OUT)
    with open(OUT, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["sha256", "path", "sharp", "tags"])
        if new:
            w.writeheader()
        for n, (h, p, nt) in enumerate(todo, 1):
            q = resolve(p)
            try:
                s = round(sharp(q), 1) if q else ""
            except Exception:
                s = ""
            w.writerow(dict(sha256=h, path=q or p, sharp=s, tags=nt))
            if n % 500 == 0:
                f.flush(); print(n, flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    sys.exit(main())
