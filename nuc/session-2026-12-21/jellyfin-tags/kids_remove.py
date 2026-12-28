"""kids_remove.py (2026-12-21): find and wipe photos of Jason's nephews in the bath / potty / nappy, or NSFW-flagged.

Jason 12-21: "remove any pictures of my nephews playing in bathtubs or nsfw. My sister took them ... Maybe the day they
were born, but I don't need anymore then that ... Can we remove them and wipe them."
Candidates (D:\\tools\\stag\\tags.db, RAM++ tags score >= 0.5): a child tag (baby, child, toddler, boy, newborn,
infant bed) AND (a bath/potty tag: bath, tub, toilet bowl, toilet seat, potty, diaper, shower, OR NSFW score >= 0.5).
Jason reviews them on the review page tab /kids (pre-ticked; he unticks keepers such as birth-day photos).
--delete SHAFILE wipes every copy of each listed sha256: the current library file (+ .xmp), its pre-conversion original
and embed backup (nsfw_move.held_copies), every path in tags.db `seen` with that exact sha256 (phone backups), and the
review thumbnail. Rows to M:\\photo-convert\\kids-removed.csv (sha + counts, no file names).
NAS note: SMB deletes go to the share's #recycle, which DSM empties Mon + Thu 00:00.
Usage: python -I kids_remove.py --list            (writes M:\\photo-convert\\kids-candidates.csv)
       python -I kids_remove.py --delete SHAFILE --do
"""
import argparse, csv, datetime, os, sqlite3, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nsfw_move

DB = r"D:\tools\stag\tags.db"
WORK = r"M:\photo-convert"
CANDS = os.path.join(WORK, "kids-candidates.csv")
OUT = os.path.join(WORK, "kids-removed.csv")
THUMBS = os.path.join(WORK, "nsfw-thumbs")
KID = ("baby", "child", "toddler", "boy", "newborn", "infant bed")
BATH = ("bath", "tub", "toilet bowl", "toilet seat", "potty", "diaper")
# 12-21 v2 (Jason: flagged baby/family photos "are perfectly fine ... Use better judgment"): the Falconsai NSFW score no
# longer counts (it flagged hugs and pyjamas at 0.94); "shower" dropped (baby-shower parties); bath tags need >= 0.6;
# NudeNet exposure (nude_score.py, M:\photo-convert\nude-scores.csv) >= 0.45 also counts.
NUDE = r"M:\photo-convert\nude-scores.csv"


def nude():
    if not os.path.exists(NUDE):
        return {}
    with open(NUDE, encoding="utf-8", newline="") as f:
        return {r["sha256"]: float(r["exposed"]) for r in csv.DictReader(f) if r["exposed"] not in ("",)}


def resolve(path):
    if os.path.exists(path):
        return path
    stem = os.path.splitext(path)[0]
    for ext in (".webp", ".mp4"):
        if os.path.exists(stem + ext):
            return stem + ext
    return None


def candidates():
    c = sqlite3.connect(DB)
    ph = lambda t: "(" + ",".join("?" * len(t)) + ")"
    rows = c.execute(f"""select f.sha256, f.path, f.kind,
        exists(select 1 from tags t where t.sha256=f.sha256 and t.tag in {ph(BATH)} and t.score>=0.6)
        from files f where
        exists(select 1 from tags t where t.sha256=f.sha256 and t.tag in {ph(KID)} and t.score>=0.5)
        order by f.path""", BATH + KID).fetchall()
    c.close()
    nd = nude()
    return [dict(sha256=s, path=p, kind=k) for s, p, k, bath in rows if bath or nd.get(s, 0) >= 0.45]


BLUR = r"M:\photo-convert\blur-scores.csv"
BLUR_MAX = 60.0   # sharpness below this = shown on the Blurry tab (12-21 Jason: "big blurs ... review for delete")


def blur_candidates():
    """Blurry tab: images with sharpness < BLUR_MAX from blur_scan.py, blurriest first."""
    if not os.path.exists(BLUR):
        return []
    with open(BLUR, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["sharp"] and float(r["sharp"]) < BLUR_MAX]
    rows.sort(key=lambda r: float(r["sharp"]))
    return [dict(sha256=r["sha256"], path=r["path"], kind="image", sharp=float(r["sharp"]), tags=int(r["tags"]))
            for r in rows]


def removed():
    if not os.path.exists(OUT):
        return set()
    with open(OUT, encoding="utf-8", newline="") as f:
        return {r["sha256"] for r in csv.DictReader(f) if r["status"] == "wiped"}


def wipe(sha, path):
    c = sqlite3.connect(DB)
    paths = {p for (p,) in c.execute("select path from seen where sha256=?", (sha,))}
    c.close()
    cur = resolve(path)
    if cur:
        paths.add(cur)
        paths.update(nsfw_move.held_copies(cur) if cur.startswith(nsfw_move.LIB) else [])
    n = 0
    for p in paths:
        for q in (p, p + ".xmp"):
            if os.path.isfile(q):
                os.remove(q); n += 1
    t = os.path.join(THUMBS, sha + ".jpg")
    if os.path.exists(t):
        os.remove(t)
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--delete")
    ap.add_argument("--do", action="store_true")
    ap.add_argument("--source", default="kids", choices=["kids", "blur"])
    a = ap.parse_args()
    if a.list:
        items = candidates()
        with open(CANDS, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, ["sha256", "path", "kind"]); w.writeheader(); w.writerows(items)
        print("candidates", len(items))
        return
    want = {l.strip() for l in open(a.delete, encoding="utf-8") if l.strip()}
    pool = blur_candidates() if a.source == "blur" else candidates()
    items = [i for i in pool if i["sha256"] in want and i["sha256"] not in removed()]
    print(f"wipe {len(items)}{'' if a.do else ' (dry run)'}", flush=True)
    if not a.do:
        return
    new = not os.path.exists(OUT)
    counts = {}
    with open(OUT, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["time", "sha256", "status", "files"])
        if new:
            w.writeheader()
        for i, it in enumerate(items, 1):
            try:
                n, status = wipe(it["sha256"], it["path"]), "wiped"
            except Exception as e:
                n, status = 0, f"error {type(e).__name__}"
            counts[status] = counts.get(status, 0) + 1
            w.writerow(dict(time=datetime.datetime.now().isoformat(timespec="seconds"), sha256=it["sha256"],
                            status=status, files=n)); f.flush()
            if i % 50 == 0:
                print(i, counts, flush=True)
    print("done", counts, flush=True)


if __name__ == "__main__":
    main()
