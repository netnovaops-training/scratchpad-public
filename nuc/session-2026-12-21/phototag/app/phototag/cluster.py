"""cluster.py: groups unnamed look-alikes and auto-assigns names.

- recluster(): HDBSCAN over the embeddings of detections that have no assignment, per kind (face/pet).
- auto_assign(identity): centroid = mean of that identity's ACCEPTED embeddings only (auto ones never feed it, so it
  cannot drift). Every unassigned detection scoring >= threshold and closer to this identity than to any other
  becomes 'auto' with its score. Old auto rows that no longer qualify are removed. Desired-state: safe to re-run.
- Jason 2026-12-21 "if not sure put them aside": scores within UNSURE_BAND below the threshold are NOT assigned and
  never written to files; the page lists them in an "Unsure" pile (unsure()).
"""
import time

import numpy as np

from common import FACE_THRESHOLD, PET_THRESHOLD, queue_writes, tx

UNSURE_BAND = 0.10


def _emb(blob):
    return np.frombuffer(blob, dtype=np.float32)


def threshold(con, iid):
    r = con.execute("SELECT kind, threshold FROM identities WHERE id=?", (iid,)).fetchone()
    return r["threshold"] or (FACE_THRESHOLD if r["kind"] == "face" else PET_THRESHOLD)


def centroids(con, kind):
    """{identity_id: unit centroid} from accepted detections."""
    out, acc = {}, {}
    for r in con.execute("SELECT a.identity_id, d.emb FROM assignments a JOIN detections d ON d.id=a.detection_id "
                         "JOIN identities i ON i.id=a.identity_id WHERE a.source='accepted' AND i.kind=?", (kind,)):
        acc.setdefault(r[0], []).append(_emb(r[1]))
    for iid, es in acc.items():
        c = np.mean(es, axis=0)
        out[iid] = c / (np.linalg.norm(c) + 1e-9)
    return out


def _free(con, kind, iid=None):
    """Detections with no assignment, minus those Jason rejected for this identity."""
    q = ("SELECT d.id, d.photo_id, d.emb FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id "
         "WHERE d.kind=? AND (a.detection_id IS NULL OR (a.source='auto' AND a.identity_id=?))")
    return con.execute(q, (kind, iid if iid is not None else -1)).fetchall()


def auto_assign(con, iid, queue=True, request_id=None):
    """Recompute this identity's auto assignments. Returns the number of photos whose desired tags changed."""
    kind = con.execute("SELECT kind FROM identities WHERE id=?", (iid,)).fetchone()["kind"]
    cents = centroids(con, kind)
    touched = set()
    with tx(con):
        old = {r[0]: r[1] for r in con.execute(
            "SELECT a.detection_id, d.photo_id FROM assignments a JOIN detections d ON d.id=a.detection_id "
            "WHERE a.identity_id=? AND a.source='auto'", (iid,))}
        con.execute("DELETE FROM assignments WHERE identity_id=? AND source='auto'", (iid,))
        if iid in cents:
            rows = _free(con, kind)
            if rows:
                E = np.stack([_emb(r["emb"]) for r in rows])
                ids = list(cents)
                C = np.stack([cents[i] for i in ids])
                S = E @ C.T
                me = ids.index(iid)
                th = threshold(con, iid)
                now = time.time()
                for k, r in enumerate(rows):
                    s = float(S[k, me])
                    if s >= th and int(np.argmax(S[k])) == me:
                        con.execute("INSERT INTO assignments(detection_id, identity_id, source, score, updated_at) "
                                    "VALUES (?,?,'auto',?,?)", (r["id"], iid, round(s, 2), now))
                        if old.pop(r["id"], None) is None:
                            touched.add(r["photo_id"])
        touched.update(old.values())          # autos that were removed also change the file
        if queue and touched:
            queue_writes(con, touched, request_id)
    return len(touched)


def unsure(con, kind, limit=200):
    """Unassigned detections whose best identity score is just under that identity's threshold."""
    cents = centroids(con, kind)
    if not cents:
        return []
    rows = _free(con, kind)
    if not rows:
        return []
    ids = list(cents)
    E = np.stack([_emb(r["emb"]) for r in rows])
    S = E @ np.stack([cents[i] for i in ids]).T
    out = []
    ths = {i: threshold(con, i) for i in ids}
    for k, r in enumerate(rows):
        j = int(np.argmax(S[k]))
        s = float(S[k, j])
        if ths[ids[j]] - UNSURE_BAND <= s < ths[ids[j]]:
            out.append({"detection_id": r["id"], "identity_id": ids[j], "score": round(s, 2)})
    out.sort(key=lambda x: -x["score"])
    return out[:limit]


def recluster(con):
    """HDBSCAN labels for unassigned detections; returns the number of groups."""
    from sklearn.cluster import HDBSCAN
    total = 0
    for kind in ("face", "pet"):
        rows = con.execute("SELECT d.id, d.emb FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id "
                           "WHERE d.kind=? AND a.detection_id IS NULL", (kind,)).fetchall()
        with tx(con):
            con.execute("UPDATE detections SET cluster=NULL WHERE kind=?", (kind,))
            if len(rows) < 3:
                continue
            E = np.stack([_emb(r["emb"]) for r in rows])
            labels = HDBSCAN(min_cluster_size=3, min_samples=2, metric="euclidean",
                             cluster_selection_epsilon=0.0).fit_predict(E)
            con.executemany("UPDATE detections SET cluster=? WHERE id=?",
                            [(int(l) if l >= 0 else None, r["id"]) for l, r in zip(labels, rows)])
            total += int(labels.max()) + 1 if labels.max() >= 0 else 0
    return total
