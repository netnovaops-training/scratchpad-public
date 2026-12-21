"""Read-only: how many 'New Music Backup' songs already exist in Library (beets DB) or Jason's Music, by normalized 'artist title'.
Ticket P2-BAK-music-clean-up-nas-never-happened, 2026-12-09."""
import re, sqlite3, os, sys
H = os.path.expanduser("~/music-sort")
def norm(s):
    s = s.lower()
    s = re.sub(r"\.(mp3|flac|m4a|wav|ogg|opus|aac|wma)$", "", s)
    s = re.sub(r"^\s*\d+[\s.\-_)]*", "", s)
    s = re.sub(r"\b(feat|ft|featuring)\b.*?(?= - |$)", "", s)
    s = re.sub(r"[\[\(].*?[\]\)]", "", s)
    return re.sub(r"[^a-z0-9]+", "", s)
def title_only(s):
    b = norm(s.split(" - ", 1)[1]) if " - " in s else norm(s)
    return b
lib, libt = set(), set()
db = sqlite3.connect(os.path.join(H, "library.db"))
for a, t in db.execute("select artist, title from items"):
    lib.add(norm(f"{a or ''} - {t or ''}")); libt.add(norm(t or ""))
jm, jmt = set(), set()
for line in open(os.path.join(H, "jm-sizes.tsv"), encoding="utf-8", errors="replace"):
    b = os.path.basename(line.rstrip("\n").split("\t", 1)[1])
    jm.add(norm(b)); jmt.add(title_only(b))
c = {"lib": 0, "jm": 0, "title-only": 0, "none": 0, "nonaudio": 0}
miss = []
for line in open(os.path.join(H, "nmb-inventory.tsv"), encoding="utf-8", errors="replace"):
    b = os.path.basename(line.rstrip("\n").split("\t")[2])
    if not re.search(r"\.(mp3|flac)$", b, re.I): c["nonaudio"] += 1; continue
    k = norm(b)
    if k in lib: c["lib"] += 1
    elif k in jm: c["jm"] += 1
    elif title_only(b) in libt or title_only(b) in jmt: c["title-only"] += 1
    else: c["none"] += 1; miss.append(b)
print(c)
open(os.path.join(H, "nmb-not-found.txt"), "w").write("\n".join(miss) + "\n")
print("\n".join(miss[:12]))
