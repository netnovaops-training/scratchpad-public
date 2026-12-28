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
                         "JOIN identities i ON i.id=a.identity_id WHERE a.source='accepted' AND i.kind=? "
                         "AND i.name <> 'Unknown person'", (kind,)):   # 12-22: strangers' mean must not pull faces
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


# 12-22 afk (Jason: "smart match, writes only confident names, rest to Unsure"). Scoring changed from one mean face
# per name to the mean of the 3 closest ACCEPTED faces of that name ("several looks": child/adult, glasses, ...).
# Leave-one-out on Jason's 10,197 accepted faces (tools/calibrate.py): right name 97.1% (mean face: 38.0%);
# at score >= 0.55 and >= 0.05 ahead of the next name it covers 79% at 99.5% precision. Pets (1,759): 0.65 / 0.10
# gives ~97% precision, so pets stay stricter. Anything not clearly ahead goes to Unsure, never to the file.
KNN_K = 3
KNN_TH = {"face": 0.55, "pet": 0.65}
MARGIN = {"face": 0.05, "pet": 0.10}
MIN_ACCEPTED = 2          # a name needs at least 2 accepted faces before it can claim others


def _accepted(con, kind):
    rows = con.execute("SELECT a.identity_id, d.emb FROM assignments a JOIN detections d ON d.id=a.detection_id "
                       "JOIN identities i ON i.id=a.identity_id WHERE a.source='accepted' AND i.kind=?",
                       (kind,)).fetchall()
    if not rows:
        return [], None, None
    lab = np.array([r[0] for r in rows])
    E = np.stack([_emb(r[1]) for r in rows])
    E /= np.linalg.norm(E, axis=1, keepdims=True) + 1e-9
    ids = [i for i in np.unique(lab) if (lab == i).sum() >= MIN_ACCEPTED]
    return ids, lab, E


def score_free(con, kind):
    """For every detection with no decision (no assignment, or only an auto one): best name, its score and how far
    ahead of the second name it is. [(row, iid, score, margin)]."""
    ids, lab, A = _accepted(con, kind)
    rows = con.execute("SELECT d.id, d.photo_id, d.emb FROM detections d LEFT JOIN assignments a ON "
                       "a.detection_id=d.id WHERE d.kind=? AND (a.detection_id IS NULL OR a.source='auto')",
                       (kind,)).fetchall()
    if not ids or not rows:
        return []
    cols = [np.where(lab == i)[0] for i in ids]
    out = []
    for s in range(0, len(rows), 2000):
        chunk = rows[s:s + 2000]
        E = np.stack([_emb(r["emb"]) for r in chunk])
        E /= np.linalg.norm(E, axis=1, keepdims=True) + 1e-9
        S = E @ A.T
        per = np.full((len(chunk), len(ids)), -1.0)
        for j, c in enumerate(cols):
            k = min(KNN_K, len(c))
            per[:, j] = np.sort(np.partition(S[:, c], -k, axis=1)[:, -k:], axis=1).mean(1)
        order = np.argsort(-per, axis=1)
        for n, r in enumerate(chunk):
            b1 = per[n, order[n, 0]]
            b2 = per[n, order[n, 1]] if len(ids) > 1 else -1.0
            out.append((r, int(ids[order[n, 0]]), float(b1), float(b1 - b2)))
    return out


def _th(con, kind):
    """Per-name score cut: the name's own Stricter/Looser setting, else the calibrated default."""
    return {r[0]: (r[1] or KNN_TH[kind]) for r in con.execute("SELECT id, threshold FROM identities WHERE kind=?",
                                                              (kind,))}


def auto_assign(con, iid=None, queue=True, request_id=None, kind=None):
    """Recompute every auto name of this kind (desired state; safe to re-run). Returns photos whose names changed.
    iid only picks the kind (kept so existing callers work)."""
    if kind is None:
        kind = con.execute("SELECT kind FROM identities WHERE id=?", (iid,)).fetchone()["kind"]
    th = _th(con, kind)
    want = {}
    for r, best, sc, mg in score_free(con, kind):
        if sc >= th.get(best, KNN_TH[kind]) and mg >= MARGIN[kind]:
            want[r["id"]] = (best, round(sc, 2), r["photo_id"])
    touched = set()
    now = time.time()
    with tx(con):
        have = {r[0]: (r[1], r[2]) for r in con.execute(
            "SELECT a.detection_id, a.identity_id, d.photo_id FROM assignments a JOIN detections d ON "
            "d.id=a.detection_id WHERE a.source='auto' AND d.kind=?", (kind,))}
        for did, (old_iid, pid) in have.items():
            if did not in want:
                con.execute("DELETE FROM assignments WHERE detection_id=? AND source='auto'", (did,))
                touched.add(pid)
        for did, (new_iid, sc, pid) in want.items():
            if did not in have:
                con.execute("INSERT INTO assignments(detection_id, identity_id, source, score, updated_at) "
                            "VALUES (?,?,'auto',?,?)", (did, new_iid, sc, now))
                touched.add(pid)
            elif have[did][0] != new_iid:
                con.execute("UPDATE assignments SET identity_id=?, score=?, updated_at=? WHERE detection_id=? "
                            "AND source='auto'", (new_iid, sc, now, did))
                touched.add(pid)
        if queue and touched:
            queue_writes(con, touched, request_id)
    return len(touched)


def unsure(con, kind, limit=200):
    """Close calls, never written to files: under the cut by at most UNSURE_BAND, or over it but not clearly ahead
    of the next name. Best guesses first."""
    th = _th(con, kind)
    out = []
    for r, best, sc, mg in score_free(con, kind):
        t = th.get(best, KNN_TH[kind])
        confident = sc >= t and mg >= MARGIN[kind]
        if not confident and sc >= t - UNSURE_BAND:
            out.append({"detection_id": r["id"], "identity_id": best, "score": round(sc, 2)})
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
