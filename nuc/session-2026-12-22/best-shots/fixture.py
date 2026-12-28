"""Rebuild the gallery test fixture: 16 scratch COPIES of real photos (3 duplicate sets + 5 with unknown faces)."""
import os, shutil, sqlite3, sys
T = r"M:\photo-convert\gallery-test"
for d in ("photos", "del", "thumbs"):
    shutil.rmtree(os.path.join(T, d), ignore_errors=True); os.makedirs(os.path.join(T, d))
for f in ("gallery.db", "gallery.db-wal", "gallery.db-shm", "gallery-decisions.csv"):
    p = os.path.join(T, f)
    if os.path.exists(p): os.remove(p)
os.makedirs(os.path.join(T, "photos", "2019", "05"))
os.environ["GALLERY_DB"] = os.path.join(T, "gallery.db")
sys.path.insert(0, r"D:\scratchpad\nuc\session-2026-12-21\jellyfin-tags")
import gallery_db as g
src = sqlite3.connect(r"file:M:\photo-convert\gallery.db?mode=ro", uri=True); src.row_factory = sqlite3.Row
rows = src.execute("SELECT * FROM photo WHERE set_id IN (SELECT set_id FROM photo WHERE set_id IS NOT NULL GROUP BY set_id "
                   "HAVING COUNT(*) BETWEEN 3 AND 4 LIMIT 3) ORDER BY set_id").fetchall()
rows += src.execute("SELECT * FROM photo WHERE set_id IS NULL AND unknown>0 LIMIT 5").fetchall()
c = g.connect()
for i, r in enumerate(rows):
    d = dict(r); rel = "2019/05/test%02d%s" % (i, os.path.splitext(r["rel"])[1])
    shutil.copyfile(os.path.join(r"\\192.168.1.68\home\Photos", r["rel"].replace("/", "\\")), os.path.join(T, "photos", rel.replace("/", "\\")))
    d.update(rel=rel, state="library", kept=0, del_path=None)
    c.execute("INSERT INTO photo(%s) VALUES (%s)" % (",".join(d), ",".join("?" * len(d))), list(d.values()))
print("fixture", c.execute("SELECT COUNT(*) FROM photo").fetchone()[0])
