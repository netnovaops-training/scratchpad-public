"""tag_unknown_people.py (2026-12-22): name every face that matches nobody "Unknown person".

Jason 12-22: "I've tagged most of the people I know, so can we just auto-tag the rest" -> answer "Match, then
Unknown": faces whose best score to every named person is below (threshold - UNSURE_BAND) get the name
"Unknown person" (kind face, protected=0, source 'accepted'). Close calls (the Unsure pile) are left for Jason.
Run ONLY after Jason has tagged Robin Lee (12-22): otherwise Robin's faces would be swallowed (accepted rows are not
re-matched by auto_assign). cluster.centroids must skip 'Unknown person' (patched 12-22) so strangers never pull
named people's faces. Undo list DATA/tag-unknown-<ts>.txt. Dry run unless env DO=1.
Run: Get-Content tag_unknown_people.py -Raw | docker exec -i [-e DO=1] phototag-web python -
"""
import os, sys, time
sys.path.insert(0, "/app")
import numpy as np  # noqa: E402
from cluster import UNSURE_BAND, centroids, threshold  # noqa: E402
from common import DATA, connect, queue_writes, tx  # noqa: E402

NAME = "Unknown person"
con = connect()
robin = con.execute("SELECT COUNT(*) FROM assignments a JOIN identities i ON i.id=a.identity_id "
                  "WHERE i.name='Robin Lee' AND a.source='accepted'").fetchone()[0]
cents = centroids(con, "face")
uid = con.execute("SELECT id FROM identities WHERE name=? AND kind='face'", (NAME,)).fetchone()
cents.pop(uid["id"] if uid else None, None)
ids = list(cents)
rows = con.execute("SELECT d.id, d.photo_id, d.emb FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id "
                   "WHERE d.kind='face' AND a.detection_id IS NULL").fetchall()
E = np.stack([np.frombuffer(r["emb"], dtype=np.float32) for r in rows])
S = E @ np.stack([cents[i] for i in ids]).T
th = np.array([threshold(con, i) for i in ids]) - UNSURE_BAND
pick = [r for k, r in enumerate(rows) if not (S[k] >= th).any()]
print(f"free faces {len(rows)}; unknown {len(pick)} in {len({r['photo_id'] for r in pick})} photos; "
      f"left for Unsure {len(rows) - len(pick)}; Robin accepted faces {robin}")
if os.environ.get("DO") != "1":
    sys.exit(0)
ref = os.path.join(DATA, "robin-ref.npy")      # Jason's 12-22 picture of Robin; no indexed face scored over 0.26
if not robin:
    if not os.path.exists(ref):
        sys.exit("stop: tag Robin Lee first")
    jb = float((E @ np.load(ref)).max())
    if jb >= 0.40:
        sys.exit(f"stop: a free face matches Robin's picture ({jb:.2f}); tag Robin first")
    print(f"Robin not among these faces (best {jb:.2f}); go")
now = time.time()
with tx(con):
    con.execute("INSERT OR IGNORE INTO identities(name, kind, protected) VALUES (?, 'face', 0)", (NAME,))
    iid = con.execute("SELECT id FROM identities WHERE name=? AND kind='face'", (NAME,)).fetchone()["id"]
    con.executemany("INSERT INTO assignments(detection_id, identity_id, source, score, updated_at) "
                    "VALUES (?,?,'accepted',NULL,?)", [(r["id"], iid, now) for r in pick])
    queue_writes(con, {r["photo_id"] for r in pick})
undo = os.path.join(DATA, f"tag-unknown-{int(now)}.txt")
open(undo, "w").write("\n".join(str(r["id"]) for r in pick))
print("tagged", len(pick), "undo", undo)
