"""gallery_catalog.py (2026-12-22): build/refresh the photo gallery's catalog (M:\\photo-convert\\gallery.db).

Ticket P2-UI-best-shots-photo-grades-f-look, section "Photo gallery for review" (Jason 12-22: "view and filter out
photographs based on ratings and duplication ... pick the best shots ... people I don't know or photos that are really
bad I can dismiss and delete and put into a deletion folder").
One row per photo (key = SHA-256 of the bytes), filled from what already exists; every source is optional:
- M:\\photo-convert\\dedup\\hash-cache.db: rel path, sha, dhash, pixels (dedup_by_tag.py, 12-22)
- Phototag snapshot (M:\\phototag\\data\\dedup-snapshot.db): mtime, size, named people/pets, unnamed-face count
- M:\\photo-convert\\dedup\\dedup-sets.csv: duplicate set id, the group it was found in, suggested keep
- M:\\photo-convert\\blur-scores.csv: sharpness (Laplacian variance) by sha
- D:\\tools\\stag\\tags.db: top RAM++ scene tags by sha
- M:\\photo-convert\\grades.db (when the grading run has made it): letter + score + subject
Re-run safe: upserts catalog columns and NEVER touches state/decisions (Jason's Keep/Safe/Dismiss survive a rebuild).
Usage: M:\\tools\\stag-venv\\Scripts\\python.exe -I gallery_catalog.py [--db PATH]
"""
import argparse, collections, csv, os, sqlite3, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gallery_db

WORK = r"M:\photo-convert"
CACHE = os.path.join(WORK, "dedup", "hash-cache.db")
SNAP = r"M:\phototag\data\dedup-snapshot.db"
SETS = os.path.join(WORK, "dedup", "dedup-sets.csv")
BLUR = os.path.join(WORK, "blur-scores.csv")
TAGS = "file:D:/tools/stag/tags.db?mode=ro"
GRADES = os.path.join(WORK, "grades.db")
SKIP_TAGS = {"person", "man", "woman", "photo", "picture", "image", "indoor", "outdoor", "white", "black", "stand",
             "sit", "wear", "shirt", "hair", "floor", "wall", "room", "day", "close-up"}


def ro(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=gallery_db.DB)
    a = ap.parse_args()
    con = gallery_db.connect(a.db)
    rows = {}
    for rel, sha, dh, px in ro(CACHE).execute("SELECT rel, sha, dh, px FROM f"):
        rows[sha] = dict(sha=sha, rel=rel, dhash=dh, px=px, size=None, mtime=None, names="", unknown=0, tags="",
                         sharp=None, set_id=None, set_group=None, set_keep=0, letter=None, score=None, subject=None,
                         taken=None, reasons="")
    if os.path.exists(GRADES):
        # every photo the grading scan has read (82k), not only the Phototag ones (12-22)
        g = ro(GRADES)
        for rel, sha, dh, px, size, mtime, taken in g.execute(
                "SELECT rel, sha256, dhash, px, size, mtime, taken FROM feat WHERE status='ok' AND sha256 IS NOT NULL"):
            r = rows.get(sha)
            if r is None:
                rows[sha] = dict(sha=sha, rel=rel, dhash=dh, px=px, size=size, mtime=mtime, names="", unknown=0, tags="",
                                 sharp=None, set_id=None, set_group=None, set_keep=0, letter=None, score=None,
                                 subject=None, taken=taken, reasons="")
            else:
                r.update(size=r["size"] or size, taken=taken)
    by_rel = {r["rel"]: r for r in rows.values()}
    if os.path.exists(SNAP):
        s = ro(SNAP)
        pid2 = {}
        for pid, path, size, mtime in s.execute("SELECT id, path, size, mtime FROM photos"):
            r = by_rel.get(path)
            if r:
                r["size"], r["mtime"] = size, mtime
                pid2[pid] = r
        names = collections.defaultdict(set)
        unknown = collections.Counter()
        for pid, kind, name, source in s.execute(
                "SELECT d.photo_id, d.kind, i.name, a.source FROM detections d LEFT JOIN assignments a ON "
                "a.detection_id=d.id LEFT JOIN identities i ON i.id=a.identity_id"):
            if pid not in pid2:
                continue
            if name and source in ("accepted", "auto"):
                names[pid].add(name)
            elif kind == "face" and source != "rejected":
                unknown[pid] += 1          # a face nobody has named = "people I don't know"
        for pid, r in pid2.items():
            r["names"] = "|".join(sorted(names[pid]))
            r["unknown"] = unknown[pid]
    if os.path.exists(SETS):
        for x in csv.DictReader(open(SETS, encoding="utf-8")):
            r = by_rel.get(x["path"])
            if r:
                r["set_id"], r["set_group"], r["set_keep"] = int(x["set"]), x["group"], int(x["keep"] == "yes")
    if os.path.exists(BLUR):
        for x in csv.DictReader(open(BLUR, encoding="utf-8")):
            r = rows.get(x["sha256"])
            if r and x["sharp"]:                 # blank = blur scan could not read the file (12-22 full run)
                r["sharp"] = float(x["sharp"])
    t = sqlite3.connect(TAGS, uri=True)
    best = collections.defaultdict(list)
    shas = list(rows)
    for i in range(0, len(shas), 500):
        chunk = shas[i:i + 500]
        for sha, tag, score in t.execute(
                f"SELECT sha256, tag, score FROM tags WHERE model LIKE 'ram_plus%' AND score>=0.7 AND sha256 IN "
                f"({','.join('?' * len(chunk))})", chunk):
            if tag not in SKIP_TAGS:
                best[sha].append((score, tag))
    for sha, lst in best.items():
        rows[sha]["tags"] = "|".join(tg for _, tg in sorted(lst, reverse=True)[:6])
    if os.path.exists(GRADES):
        g = ro(GRADES)
        cols = {c[1] for c in g.execute("PRAGMA table_info(grade)")}
        if {"sha256", "letter", "score"} <= cols:
            subj = "subject" if "subject" in cols else "NULL"
            tk = "taken" if "taken" in cols else "NULL"
            rs = "reasons" if "reasons" in cols else "''"
            for sha, letter, score, sub, taken, why in g.execute(
                    f"SELECT sha256, letter, score, {subj}, {tk}, {rs} FROM grade WHERE status='ok'"):
                if sha in rows:
                    rows[sha].update(letter=letter, score=score, subject=sub, taken=taken, reasons=why or "")
                    if "blurry" in (why or "") and rows[sha]["sharp"] is None:
                        rows[sha]["sharp"] = 0.0      # so the gallery's Blurry filter (sharp < 60) finds it
    gallery_db.upsert_catalog(con, rows.values())
    n = con.execute("SELECT COUNT(*), SUM(set_id IS NOT NULL), SUM(unknown>0), SUM(letter IS NOT NULL) FROM photo").fetchone()
    print(f"catalog: {n[0]} photos, {n[1]} in duplicate sets, {n[2]} with unnamed faces, {n[3]} graded", flush=True)


if __name__ == "__main__":
    sys.exit(main())
