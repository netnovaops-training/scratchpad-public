"""dup_check.py (2026-12-21): find REAL exact duplicates among Jason's photos/videos (Jason: "Exact copies",
"Delete extras now").

tags.db `seen` holds 90,527 paths / 78,252 hashes, but many paths are old names of files since moved, renamed or
converted, so a hash group there is only a lead. This script, per group with 2+ paths: keeps paths that still exist,
re-hashes each (SHA-256 of the bytes on disk now), and writes groups that still have 2+ identical files.
Keep rule: the copy in the photo library (\\\\NAS\\home\\Photos) first, else the oldest modified time, else the shortest
path. Output M:\\photo-convert\\dup-groups.csv (group, sha256, keep, path, size). Read-only: deletes NOTHING.
Deleting is a separate, confirmed step.
Usage: python -I dup_check.py
"""
import collections, csv, hashlib, os, sqlite3, sys

DB = r"D:\tools\stag\tags.db"
OUT = r"M:\photo-convert\dup-groups.csv"
LIB = r"\\192.168.1.68\home\Photos"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    c = sqlite3.connect(DB)
    by = collections.defaultdict(set)
    for p, h in c.execute("select path, sha256 from seen"):
        by[h].add(p)
    c.close()
    leads = [(h, sorted(ps)) for h, ps in by.items() if len(ps) > 1]
    print("leads", len(leads), flush=True)
    groups = extra = size_extra = 0
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["group", "sha256", "keep", "path", "size"]); w.writeheader()
        for i, (h, paths) in enumerate(leads, 1):
            real = []
            for p in paths:
                try:
                    if os.path.isfile(p) and sha(p) == h:
                        real.append(p)
                except OSError:
                    pass
            if len(real) > 1:
                groups += 1
                real.sort(key=lambda p: (not p.startswith(LIB), os.path.getmtime(p), len(p)))
                sz = os.path.getsize(real[0])
                extra += len(real) - 1; size_extra += sz * (len(real) - 1)
                for k, p in enumerate(real):
                    w.writerow(dict(group=groups, sha256=h, keep="yes" if k == 0 else "no", path=p, size=sz))
                f.flush()
            if i % 500 == 0:
                print(i, "groups", groups, "extra", extra, "GB", round(size_extra / 1e9, 1), flush=True)
    print("done groups", groups, "extra", extra, "GB", round(size_extra / 1e9, 1), flush=True)


if __name__ == "__main__":
    sys.exit(main())
