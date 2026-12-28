"""tag_jun.py (2026-12-22): seed Robin Lee (face identity id 7) from Jason's two phone pictures, then let Phototag match.

Jason 12-22 sent two pictures of Robin (Nov 26 IMG_20261126_222752 + an Oct 25 screenshot); their faces agree 0.665.
DATA/robin-ref.npy = mean of both. Seeds = free faces scoring >= SEED with that mean (strict: same-person pairs here
score 0.6+; strangers < 0.3) -> source 'accepted'. Then cluster.auto_assign(7) adds the rest at the normal bar.
Dry run unless env DO=1. Run: Get-Content tag_jun.py -Raw | docker exec -i [-e DO=1] phototag-web python -
"""
import os, sys, time
sys.path.insert(0, "/app")
import numpy as np  # noqa: E402
from cluster import auto_assign  # noqa: E402
from common import DATA, connect, queue_writes, tx  # noqa: E402

SEED, ROBIN = 0.55, 7
con = connect()
assert con.execute("SELECT name FROM identities WHERE id=?", (ROBIN,)).fetchone()["name"] == "Robin Lee"
q = np.load(os.path.join(DATA, "robin-ref.npy"))
rows = con.execute("SELECT d.id, d.photo_id, d.emb, p.path FROM detections d JOIN photos p ON p.id=d.photo_id "
                   "LEFT JOIN assignments a ON a.detection_id=d.id "
                   "WHERE d.kind='face' AND (a.detection_id IS NULL OR a.source='auto')").fetchall()
s = np.stack([np.frombuffer(r["emb"], dtype=np.float32) for r in rows]) @ q
order = np.argsort(-s)
seeds = [rows[k] for k in order if s[k] >= SEED]
print("best", [(rows[k]["path"].rsplit("/", 1)[-1], round(float(s[k]), 2)) for k in order[:8]])
print("seeds", len(seeds))
if os.environ.get("DO") != "1" or not seeds:
    sys.exit(0)
now = time.time()
with tx(con):
    con.executemany("INSERT OR REPLACE INTO assignments(detection_id, identity_id, source, score, updated_at) "
                    "VALUES (?,?,'accepted',?,?)", [(r["id"], ROBIN, None, now) for r in seeds])
    queue_writes(con, {r["photo_id"] for r in seeds})
open(os.path.join(DATA, f"tag-robin-{int(now)}.txt"), "w").write("\n".join(str(r["id"]) for r in seeds))
print("auto-matched photos changed:", auto_assign(con, ROBIN))
print("Robin faces now:", con.execute("SELECT COUNT(*) FROM assignments WHERE identity_id=?", (ROBIN,)).fetchone()[0])
