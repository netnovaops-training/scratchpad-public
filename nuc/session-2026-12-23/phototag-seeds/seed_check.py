"""Read-only: each labelled seed vs Phototag's accepted faces (mean of 3 closest per name, as cluster.py)."""
import json, sqlite3, numpy as np
faces = {f["n"]: f for f in json.load(open("/tmp/seeds/faces.json"))}
lab = [l.split(" ", 1) for l in open("/tmp/seeds/labels.txt").read().splitlines() if l.strip()]
con = sqlite3.connect("file:/db/phototag.db?mode=ro", uri=True)
rows = con.execute("SELECT i.name, d.emb FROM assignments a JOIN detections d ON d.id=a.detection_id JOIN identities i "
                   "ON i.id=a.identity_id WHERE a.source='accepted' AND i.kind='face' AND i.name<>'Unknown person'").fetchall()
names = np.array([r[0] for r in rows]); A = np.stack([np.frombuffer(r[1], np.float32) for r in rows])
A /= np.linalg.norm(A, axis=1, keepdims=True)
uniq = sorted(set(names)); cols = {u: np.where(names == u)[0] for u in uniq}
by = {}
for n, name in lab:
    by.setdefault(name, []).append(np.array(faces[int(n)]["emb"], np.float32))
for name, es in by.items():
    e = np.mean(es, 0); e /= np.linalg.norm(e)
    s = A @ e
    sc = sorted(((np.sort(s[c])[-3:].mean(), u) for u, c in cols.items()), reverse=True)[:2]
    # free (unnamed) faces that look like this seed
    print(f"{name:22s} n={len(es)} best={sc[0][1]} {sc[0][0]:.2f} | 2nd={sc[1][1]} {sc[1][0]:.2f}")
