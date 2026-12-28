"""portfolio_pick.py (2026-12-22): choose which graded photos get a Portfolio entry in Jellyfin.

Jason 12-22: "only do the ones that tagged strongest ... people or dogs or cats with more than 20 tags ... landscapes
flowers and gardens and others ... that score better than a C". Picked answer: "A's first, B's later".
Rule (phase 1): camera photos only (EXIF Make/Model), never screenshots/documents/memes/ai, never kids-removal
candidates (NSFW is never graded), one photo per look-alike group (burst set, CLIP >= 0.92, dhash <= 8).
  - People/pet subjects: only when a named person/pet with > 20 tagged photos is in it; grade A or B.
  - Everything else (landscape, flowers, garden, water, sky, ...): grade A.   (PHASE=2 adds B for these.)
Writes M:/photo-convert/portfolio/pick.json: [{sha, rel, score, letter, grade, subject, parts, taken, names, lists}].
"""
import collections, json, os, sqlite3, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grade_finalize as gf

DB = r"M:\photo-convert\grades.db"
NAMES = r"M:\phototag\data\photo-names.json"
BEST = r"M:\photo-convert\best-lists.json"
OUT = r"M:\photo-convert\portfolio\pick.json"
PHASE = int(os.environ.get("PHASE", "1"))
PEOPLE = {"kids", "portrait", "group", "selfie", "party", "dog", "cat"}
SPECIES = {"Pet-Bird", "Pet-Bear", "Pet-Horse", "Pet-Elephant", "Pet-Cow", "Pet-Sheep", "Pet-Giraffe", "Pet-Zebra",
           "Person-Unknown person"}
BANDS = {"A": (83, 101), "B": (68, 83), "C": (54, 68), "D": (39, 54), "F": (0, 39)}


def plus_minus(letter, score):
    """A+/A/A- : thirds of the letter's library band (thresholds D39 C54 B68 A83). F has no +/-."""
    if letter == "F":
        return "F"
    lo, hi = BANDS[letter]
    t = (min(max(score, lo), hi - 1) - lo) / (hi - lo)
    return letter + ("+" if t >= 2 / 3 else "" if t >= 1 / 3 else "-")


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    names = json.load(open(NAMES, encoding="utf-8"))
    count = collections.Counter(t for v in names.values() for t in v)
    strong = {t for t, k in count.items() if k > 20 and t not in SPECIES}
    feat = {}
    for r in con.execute("SELECT sha256, rel, exif_json, dhash FROM feat WHERE status='ok' AND sha256 IS NOT NULL"):
        f = feat.setdefault(r["sha256"], {"rels": [], "exif": r["exif_json"], "dhash": r["dhash"]})
        f["rels"].append(r["rel"])
    set_of = {s: i for i, s in con.execute("SELECT set_id, sha256 FROM sets WHERE kind='burst'")}
    sys.path.insert(0, r"D:\scratchpad\nuc\session-2026-12-21\jellyfin-tags")
    import kids_remove
    kids = {k["sha256"] for k in kids_remove.candidates()}
    best = json.load(open(BEST, encoding="utf-8"))
    in_list = collections.defaultdict(list)
    for lst, rels in best.items():
        for rel in rels:
            in_list[rel].append(lst)
    cand = []
    for g in con.execute("SELECT * FROM grade WHERE letter IN ('A','B')"):
        g = dict(g)
        f = feat.get(g["sha256"])
        if not f or g["sha256"] in kids or g["subject"] in gf.NOT_TOP | {"ai"}:
            continue
        ex = json.loads(f["exif"] or "{}")
        if not (ex.get("Make") or ex.get("Model")):
            continue
        rels = f["rels"]
        if any(x.lower().startswith(("ai-photos/", "private")) or "nsfw" in x.lower() for x in rels):
            continue
        tags = sorted({t for x in rels for t in names.get(x, [])})
        named = [t for t in tags if t in strong]
        if named:
            keep = True
        elif g["subject"] in PEOPLE:
            keep = False
        else:
            keep = g["letter"] == "A" or PHASE >= 2
        if keep:
            g.update(parts=json.loads(g["parts_json"]), names=tags, dhash=f["dhash"],
                     lists=sorted({l for x in rels for l in in_list.get(x, [])}))
            cand.append(g)
    cand.sort(key=lambda r: (-r["score"], -r["parts"].get("sharp", 0)))
    emb = gf.load_emb()
    pick, mat, dhs, seen_sets = [], np.zeros((0, 1), np.float32), [], set()
    for r in cand:                                     # same de-dup as the Best lists, without per-day caps
        s_ = set_of.get(r["sha256"])
        if s_ and s_ in seen_sets:
            continue
        e = emb.get(r["sha256"])
        if e is not None and len(mat) and float(np.max(mat @ e)) >= 0.92:
            continue
        if r["dhash"] and any(bin(int(r["dhash"]) ^ int(d)).count("1") <= 8 for d in dhs):
            continue
        pick.append(r)
        if s_:
            seen_sets.add(s_)
        if e is not None:
            mat = e[None, :] if not len(mat) or mat.shape[1] != len(e) else np.vstack([mat, e[None, :]])
        if r["dhash"]:
            dhs.append(r["dhash"])
    out = [{"sha": r["sha256"], "rel": r["rel"], "score": r["score"], "letter": r["letter"],
            "grade": plus_minus(r["letter"], r["score"]), "subject": r["subject"], "parts": r["parts"],
            "taken": r["taken"], "names": r["names"], "lists": r["lists"], "rels": feat[r["sha256"]]["rels"]} for r in pick]
    json.dump(out, open(OUT, "w", encoding="utf-8"), indent=0)
    c = collections.Counter(("named" if any(t in strong for t in o["names"]) else "other") + " " + o["letter"] for o in out)
    print(len(cand), "candidates ->", len(out), "picked", dict(c))
    print(collections.Counter(o["subject"] for o in out).most_common())


if __name__ == "__main__":
    main()
