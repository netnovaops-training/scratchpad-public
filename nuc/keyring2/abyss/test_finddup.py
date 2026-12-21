#!/usr/bin/env python3
"""test_finddup.py - Find duplicates (2026-11-24, Jason: "Remove duplicates from the list"; show only the LATEST
version, older copies behind a toggle). find.py in-process with scratch sources; nothing live, nothing deleted.
Checks: three copies of guide.pdf (two sources, one nested folder, different times) = ONE row, the newest; the two
others in "older" newest first; "also" names the other source; a different file stays its own row; next_offset
moves by raw rows; an offline newest copy gives way to the newest ONLINE one; no source file was touched.
"""
import os
import sys
import tempfile
import time

T = tempfile.mkdtemp(prefix="abyss-finddup-")
A, B = os.path.join(T, "drive"), os.path.join(T, "nas")
os.makedirs(os.path.join(A, "Novashare", "novashare-guide"))
os.makedirs(B)
files = {os.path.join(A, "Novashare", "guide.pdf"): 1700000000, os.path.join(A, "Novashare", "novashare-guide", "guide.pdf"): 1700500000,
         os.path.join(B, "Guide.PDF"): 1600000000, os.path.join(B, "other.pdf"): 1650000000}
for p, t in files.items():
    open(p, "wb").write(b"%PDF-1.4 " + p.encode())
    os.utime(p, (t, t))
os.environ.update(ABYSS_FIND="share-drive=%s,nas-photos=%s" % (A, B), ABYSS_FIND_DB=os.path.join(T, "idx", "find.db"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import find  # noqa: E402

fails = 0


def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra)[:200] + "]") if extra else ""), flush=True)


before = {p: (os.stat(p).st_mtime, open(p, "rb").read()) for p in files}
find.rebuild()
j = find.search("guide")
rows = j["items"]
check("three guide.pdf copies = one row", len(rows) == 1, [r["path"] for r in rows])
top = rows[0]
check("the row is the newest copy", top["path"] == "Novashare/novashare-guide/guide.pdf" and top["src"] == "share-drive", top["path"])
check("older: the other two, newest first", [o["path"] for o in top["older"]] == ["Novashare/guide.pdf", "Guide.PDF"], top["older"])
check("also names the other source", top["also"] == ["nas-photos"], top["also"])
j2 = find.search("")
check("a different file stays its own row", sorted(r["name"] for r in j2["items"]) == ["guide.pdf", "other.pdf"])
check("next_offset moves by raw rows (4)", j2["next_offset"] == 4 and j2["total"] == 4, (j2["next_offset"], j2["total"]))
real = find.probe
find.probe = lambda n, fresh=False: "offline" if n == "share-drive" else "online"
j3 = find.search("guide")
check("newest copy offline: the row is the newest ONLINE copy (Add gets a readable one)",
      j3["items"][0]["src"] == "nas-photos" and len(j3["items"][0]["older"]) == 2, j3["items"][0]["src"])
find.probe = real
check("no source file touched (read-only)", all((os.stat(p).st_mtime, open(p, "rb").read()) == v for p, v in before.items()))
print("ALL PASS" if not fails else "SOME FAILED", flush=True)
sys.exit(1 if fails else 0)
