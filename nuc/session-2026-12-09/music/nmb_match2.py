"""Read-only, stricter than nmb_match.py: a New Music Backup song counts as 'already kept' only when artist AND title
INCLUDING the mix name match Library (beets DB) or a Jason's Music file name. Brackets are kept, so a remix never
matches its original. Writes ~/music-sort/nmb-fold.tsv (songs to copy into Jason's Music). 2026-12-09, Jason: fold
the songs found only in the backup into Jason's Music, then retire the backup."""
import os, re, sqlite3

H = os.path.expanduser("~/music-sort")
AUDIO = re.compile(r"\.(mp3|flac)$", re.I)


def norm(s):
    s = s.lower()
    s = re.sub(r"\.(mp3|flac|m4a|wav|ogg|opus|aac|wma)$", "", s)
    s = re.sub(r"^\s*\d+[\s.\-_)]*", "", s)            # leading track number
    s = re.sub(r"\((\d+)\)\s*$", "", s)                 # Windows copy suffix " (1)"
    s = re.sub(r"\b(feat|ft|featuring)\b\.?", " ", s)   # feat. word only; the guest's name stays
    return re.sub(r"[^a-z0-9]+", "", s)


keys = set()
db = sqlite3.connect(os.path.join(H, "library.db"))
for a, t in db.execute("select artist, title from items"):
    keys.add(norm(f"{a or ''} - {t or ''}"))
for line in open(os.path.join(H, "jm-sizes.tsv"), encoding="utf-8", errors="replace"):
    keys.add(norm(os.path.basename(line.rstrip("\n").split("\t", 1)[1])))

kept, fold = 0, []
for line in open(os.path.join(H, "nmb-inventory.tsv"), encoding="utf-8"):
    md5, size, path = line.rstrip("\n").split("\t")
    b = os.path.basename(path)
    if not AUDIO.search(b):
        continue
    if norm(b) in keys:
        kept += 1
    else:
        fold.append((md5, size, path[2:]))
seen, out = set(), []
for md5, size, p in fold:                                # one copy per md5 (the 9 exact dupes are gone already)
    if md5 not in seen:
        seen.add(md5); out.append(f"{md5}\t{size}\t{p}")
open(os.path.join(H, "nmb-fold.tsv"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("already kept", kept, "| to fold", len(out), "| GB", round(sum(int(x.split("\t")[1]) for x in out) / 1e9, 2))
