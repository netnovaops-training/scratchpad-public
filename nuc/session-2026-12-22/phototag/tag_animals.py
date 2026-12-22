"""tag_animals.py (2026-12-22): name every unnamed animal that is not a cat or dog by its type (Bird, Horse, ...).

Jason 12-22: "auto-tag anything that's an animal that's not a cat or dog" -> answer "Animal type": each gets its
YOLO type as a Phototag pet name (kind 'pet', protected=0), source 'accepted', and its photo is queued for the
normal metadata write (writer keeps first-write originals in .phototag-backup). Cats and dogs are left alone.
Undo list: DATA/tag-animals-<ts>.txt (detection ids); undo = delete those assignment rows + queue_writes.
Run inside phototag-web: docker exec -i phototag-web python - < tag_animals.py   (add --do via ARGV env, below)
"""
import os, sys, time
sys.path.insert(0, "/app")
from common import DATA, queue_writes, tx, connect  # noqa: E402

DO = os.environ.get("DO") == "1"
SKIP = {"cat", "dog"}
con = connect()
rows = con.execute("SELECT d.id, d.photo_id, d.species FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id "
                   "WHERE d.kind='pet' AND a.detection_id IS NULL").fetchall()
rows = [r for r in rows if (r["species"] or "") not in SKIP and r["species"]]
by = {}
for r in rows:
    by.setdefault(r["species"], []).append(r)
print({k: len(v) for k, v in sorted(by.items(), key=lambda x: -len(x[1]))}, "photos", len({r["photo_id"] for r in rows}))
if not DO:
    sys.exit(0)
now = time.time()
undo = os.path.join(DATA, f"tag-animals-{int(now)}.txt")
with tx(con):
    for sp, rs in by.items():
        name = sp.capitalize()
        con.execute("INSERT OR IGNORE INTO identities(name, kind, protected) VALUES (?, 'pet', 0)", (name,))
        iid = con.execute("SELECT id FROM identities WHERE name=? AND kind='pet'", (name,)).fetchone()["id"]
        con.executemany("INSERT INTO assignments(detection_id, identity_id, source, score, updated_at) "
                        "VALUES (?,?,'accepted',NULL,?)", [(r["id"], iid, now) for r in rs])
    queue_writes(con, {r["photo_id"] for r in rows})
with open(undo, "w") as fh:
    fh.write("\n".join(str(r["id"]) for r in rows))
print("tagged", len(rows), "undo list", undo)
