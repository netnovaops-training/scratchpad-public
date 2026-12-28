"""calibrate.py (2026-12-22 afk): how accurate is centroid vs k-nearest-look matching on Jason's own accepted faces?
Leave-one-out: each accepted face is scored against every name using the OTHER accepted faces only.
Read-only. Run: docker exec -i phototag-web python - < tools/calibrate.py
"""
import numpy as np
from common import connect

con = connect()
for kind in ("face", "pet"):
    rows = con.execute("SELECT a.detection_id, a.identity_id, d.emb FROM assignments a JOIN detections d ON "
                       "d.id=a.detection_id WHERE a.source='accepted' AND d.kind=?", (kind,)).fetchall()
    E = np.stack([np.frombuffer(r["emb"], np.float32) for r in rows])
    E /= np.linalg.norm(E, axis=1, keepdims=True)
    lab = np.array([r["identity_id"] for r in rows])
    ids = np.unique(lab)
    n = len(rows)
    print(f"\n{kind}: {n} accepted, {len(ids)} names")
    res = {"centroid": [], "knn3": [], "knn1": []}
    for s in range(0, n, 1000):
        S = E[s:s + 1000] @ E.T
        for k in range(S.shape[0]):
            S[k, s + k] = -9                      # leave this face out
        for m in res:
            best = np.full((S.shape[0], len(ids)), -9.0)
            for j, i in enumerate(ids):
                cols = S[:, lab == i]
                if m == "centroid":
                    mask = (lab == i)
                    C = E[mask].sum(0)
                    own = (lab[s:s + 1000] == i)
                    sc = E[s:s + 1000] @ C
                    sc = np.where(own, sc - 1.0, sc) / np.maximum(1e-9, np.where(own, np.linalg.norm(
                        C[None] - E[s:s + 1000], axis=1), np.linalg.norm(C)))
                    best[:, j] = sc
                else:
                    kk = 3 if m == "knn3" else 1
                    if cols.shape[1] == 0:
                        continue
                    top = -np.sort(-cols, axis=1)[:, :kk]
                    best[:, j] = top.mean(1) if top.shape[1] else -9
            order = np.argsort(-best, axis=1)
            b1 = best[np.arange(len(best)), order[:, 0]]
            b2 = best[np.arange(len(best)), order[:, 1]]
            res[m] += list(zip(ids[order[:, 0]] == lab[s:s + 1000], b1, b1 - b2))
    for m, r in res.items():
        ok = np.array([x[0] for x in r]); sc = np.array([x[1] for x in r]); mg = np.array([x[2] for x in r])
        print(f"  {m}: top-1 right {ok.mean():.3f}")
        for th in (0.45, 0.5, 0.55, 0.6, 0.65):
            for marg in (0.0, 0.05, 0.1):
                sel = (sc >= th) & (mg >= marg)
                if sel.sum():
                    print(f"    th {th} margin {marg}: covers {sel.mean():.2f}, precision {ok[sel].mean():.4f}")
