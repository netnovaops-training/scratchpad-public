"""tag_person.py (2026-12-22): seed a named person from Jason's reference pictures, then let Phototag match the rest.

Env: WHO=<identity name> REF=<file in DATA, mean face of Jason's pictures> [DO=1]. Same idea as tag_jun.py, plus a
margin: a face is a seed only if it scores >= SEED with the reference AND beats every other named person's centroid
by MARGIN. Built for Ezryn ("EZ", Jason 12-22 "This is ezryn"): Roman's centroid scores 0.495 vs Ezryn's pictures,
so look-alike kids must not be confused. Never touches accepted/rejected rows (Jason's own decisions); only free or
'auto' faces. Then cluster.auto_assign(identity) adds the rest at the normal bar. Undo list DATA/tag-<who>-<ts>.txt.
"""
import os, sys, time
sys.path.insert(0, "/app")
import numpy as np  # noqa: E402
from cluster import auto_assign, centroids  # noqa: E402
from common import DATA, connect, queue_writes, tx  # noqa: E402

SEED, MARGIN = 0.55, 0.15
who, ref = os.environ["WHO"], os.environ["REF"]
con = connect()
iid = con.execute("SELECT id FROM identities WHERE name=? AND kind='face'", (who,)).fetchone()["id"]
q = np.load(os.path.join(DATA, ref))
others = {i: c for i, c in centroids(con, "face").items() if i != iid}
O = np.stack(list(others.values()))
rows = con.execute("SELECT d.id, d.photo_id, d.emb FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id "
                   "WHERE d.kind='face' AND (a.detection_id IS NULL OR a.source='auto' OR "
                   "(a.source='accepted' AND a.identity_id=(SELECT id FROM identities WHERE name='Unknown person')))"
                   ).fetchall()
E = np.stack([np.frombuffer(r["emb"], dtype=np.float32) for r in rows])
s, so = E @ q, (E @ O.T).max(1)
seeds = [r for k, r in enumerate(rows) if s[k] >= SEED and s[k] - so[k] >= MARGIN]
close = sum(1 for k in range(len(rows)) if s[k] >= SEED and s[k] - so[k] < MARGIN)
print(f"{who}: seeds {len(seeds)}, held back as too close to someone else {close}")
if os.environ.get("DO") != "1" or not seeds:
    sys.exit(0)
now = time.time()
with tx(con):
    con.executemany("INSERT OR REPLACE INTO assignments(detection_id, identity_id, source, score, updated_at) "
                    "VALUES (?,?,'accepted',NULL,?)", [(r["id"], iid, now) for r in seeds])
    queue_writes(con, {r["photo_id"] for r in seeds})
open(os.path.join(DATA, f"tag-{who.replace(' ', '_')}-{int(now)}.txt"), "w").write("\n".join(str(r["id"]) for r in seeds))
print("auto-matched photos changed:", auto_assign(con, iid))
print(who, "faces now:", con.execute("SELECT COUNT(*) FROM assignments WHERE identity_id=? AND source<>'rejected'",
                                     (iid,)).fetchone()[0])
