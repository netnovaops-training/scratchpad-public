"""Load Google Photos people-screen faces as Phototag seeds (face_seeds). Desired state: re-running changes nothing.
Name rule (Jason 2026-12-23): the Phototag name with the same spelling wins; else the Phototag name the face clearly
matches (>= 0.45, mean of 3 closest accepted faces); else a NEW name with the Google spelling. Google "Jason" (beanie)
is not Jason G (0.13), so it becomes "Jason (beanie)". Usage: seed_load.py DB [--write]"""
import json, sqlite3, sys, time
import numpy as np
db, write = sys.argv[1], "--write" in sys.argv
sys.path.insert(0, "/tmp/seeds/code")
from common import connect, SCHEMA  # noqa: E402
con = sqlite3.connect(db); con.row_factory = sqlite3.Row
con.executescript(SCHEMA)  # creates face_seeds only (IF NOT EXISTS)
faces = {f["n"]: f for f in json.load(open("/tmp/seeds/faces.json"))}
lab = [l.split(" ", 1) for l in open("/tmp/seeds/labels.txt").read().splitlines() if l.strip()]
SPECIAL = {"Jason": "Jason (beanie)", "Simbad": "Sinbad"}  # Sinbad 0.449, just under the cut
idn = {r["name"]: r["id"] for r in con.execute("SELECT id, name FROM identities WHERE kind='face'")}
rows = con.execute("SELECT i.name, d.emb FROM assignments a JOIN detections d ON d.id=a.detection_id JOIN identities i "
                   "ON i.id=a.identity_id WHERE a.source='accepted' AND i.kind='face' AND i.name<>'Unknown person'").fetchall()
names = np.array([r[0] for r in rows]); A = np.stack([np.frombuffer(r[1], np.float32) for r in rows])
A /= np.linalg.norm(A, axis=1, keepdims=True)
cols = {u: np.where(names == u)[0] for u in set(names)}
by = {}
for n, g in lab:
    by.setdefault(g, []).append(int(n))
plan, new = [], 0
for g, ns in by.items():
    if g in SPECIAL:
        target = SPECIAL[g]
    elif g in idn:
        target = g
    else:
        e = np.mean([faces[n]["emb"] for n in ns], 0); e /= np.linalg.norm(e); s = A @ e
        sc, u = max((np.sort(s[c])[-3:].mean(), u) for u, c in cols.items())
        target = u if sc >= 0.45 else g
    plan.append((g, target, ns))
    print(f"{g:22s} -> {target}{'  (NEW)' if target not in idn else ''}  seeds={len(ns)}")
if write:
    now = time.time()
    with con:
        for g, target, ns in plan:
            if target not in idn:
                cur = con.execute("INSERT INTO identities(name, kind) VALUES (?, 'face')", (target,)); idn[target] = cur.lastrowid; new += 1
            for n in ns:
                f = faces[n]
                con.execute("INSERT OR IGNORE INTO face_seeds(identity_id, emb, source, created_at) VALUES (?,?,?,?)",
                            (idn[target], np.array(f["emb"], np.float32).tobytes(),
                             f"google-people-2026-12-23/{f['file']}#{n}", now))
    print("new names:", new, "| seeds:", con.execute("SELECT count(*) FROM face_seeds").fetchone()[0])
