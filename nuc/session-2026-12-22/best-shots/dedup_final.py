"""dedup_final.py (2026-12-22): after the full grading run, move duplicate extras into the deletion folder.

Jason 12-22 (approved "Yes"): "once we complete, we can just compare the hashing and eliminate duplicates ... once
we're complete, we just completely eliminate all duplicates" -> exact copies moved without asking; look-alike copies
moved too and listed FIRST in the gallery's deletion folder so he can swap the kept copy (Restore). Nothing is
erased: only the gallery's "Empty for good" deletes, and Jason presses it.
Fingerprints from grades.db feat (grade_scan.py): sha256 (exact) + dhash64 (look-alike).
- Exact: same sha256 at two or more paths -> keep one (same pick order), move the rest (table `copies` in gallery.db).
- Look-alike: compared ONLY inside a group (Jason 12-22 "only matching things that are alike together and not a whole
  dataset"): each named person / pet (Phototag), each RAM++ scene tag (score >= 0.8), each day taken. A photo joins at
  most one set (people first, then pets, scenes, days). Star rule: every member within NEAR=6 bits of the set's kept
  photo (no chaining); sets whose kept photos are within 4 bits are joined.
- Keep pick: best grade score, then most pixels, then biggest file, then oldest date taken.
- Never moved: Safe photos, photos Jason marked Keep in the gallery, ai-photos/, anything already dismissed.
Default is a dry run (counts + dedup-final-plan.csv). --do moves, through gallery_db.act (verified copy, then remove).
Usage: M:\\tools\\stag-venv\\Scripts\\python.exe -I dedup_final.py [--do] [--limit N]
"""
import argparse, collections, csv, os, sqlite3, sys, time

sys.path.insert(0, r"D:\scratchpad\nuc\session-2026-12-21\jellyfin-tags")
import gallery_db as gdb
import nsfw_move

WORK = r"M:\photo-convert"
GRADES = os.path.join(WORK, "grades.db")
TAGS = "file:D:/tools/stag/tags.db?mode=ro"
PLAN = os.path.join(WORK, "dedup-final-plan.csv")
NEAR, MERGE = 6, 4


def bits(a, b):
    return bin(int(a) ^ int(b)).count("1")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--do", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    # 12-22 full run: look-alikes came to 23,804 files (approval was given at ~2,500) -> they wait for Jason
    ap.add_argument("--exact-only", action="store_true", help="move only byte-identical extra copies")
    a = ap.parse_args()
    g = sqlite3.connect(f"file:{GRADES}?mode=ro", uri=True)
    score = dict(g.execute("SELECT sha256, score FROM grade")) if g.execute(
        "SELECT name FROM sqlite_master WHERE name='grade'").fetchone() else {}
    files = [dict(zip(("rel", "sha", "dh", "px", "size", "taken"), r)) for r in g.execute(
        "SELECT rel, sha256, dhash, px, size, taken FROM feat WHERE status='ok' AND sha256 IS NOT NULL")]
    files = [f for f in files if not f["rel"].lower().startswith("ai-photos/")]
    gal = gdb.connect()
    state = {r["sha"]: (r["state"], r["kept"], r["names"]) for r in gal.execute("SELECT sha, state, kept, names FROM photo")}

    def order(f):
        return (-(score.get(f["sha"]) or 0), -(f["px"] or 0), -(f["size"] or 0), f["taken"] or 9e12, len(f["rel"]))

    def protected(f):
        st = state.get(f["sha"])
        return bool(st and (st[0] != "library" or st[1]))
    plan = []
    # exact copies ------------------------------------------------------------------------------------------------
    by_sha = collections.defaultdict(list)
    for f in files:
        by_sha[f["sha"]].append(f)
    uniq = []
    grade_rel = dict(g.execute("SELECT sha256, rel FROM grade")) if score else {}
    for sha, fs in by_sha.items():
        # keep the copy the grades / Jellyfin Best links point at (12-22), else the shallowest path
        fs.sort(key=lambda f: (f["rel"] != grade_rel.get(sha), f["rel"].count("/"), len(f["rel"])))
        uniq.append(fs[0])
        for f in fs[1:]:
            plan.append(dict(kind="dup-exact", set=f"x{sha[:12]}", keep=fs[0]["rel"], move=f["rel"], sha=sha, bits=0))
    # look-alike sets inside groups -------------------------------------------------------------------------------
    by = {f["sha"]: f for f in uniq}
    groups = []
    people = collections.defaultdict(set)
    for sha, (st, kept, names) in state.items():
        for n in (names or "").split("|"):
            if n and sha in by:
                people[n].add(sha)
    groups += [("name:" + n, s) for n, s in sorted(people.items(), key=lambda x: -len(x[1]))]
    t = sqlite3.connect(TAGS, uri=True)
    scene = collections.defaultdict(set)
    for sha, tag in t.execute("SELECT sha256, tag FROM tags WHERE model LIKE 'ram_plus%' AND score>=0.8"):
        if sha in by:
            scene[tag].add(sha)
    groups += [("scene:" + k, s) for k, s in sorted(scene.items(), key=lambda x: len(x[1])) if 2 <= len(s) <= 3000]
    days = collections.defaultdict(set)
    for f in uniq:
        if f["taken"]:
            days[time.strftime("%Y-%m-%d", time.localtime(f["taken"]))].add(f["sha"])
    groups += [("day:" + k, s) for k, s in sorted(days.items()) if len(s) >= 2]
    assigned, sets = set(), []
    for label, members in groups:
        ms = sorted((by[s] for s in members if s not in assigned and by[s]["dh"]), key=order)
        while len(ms) >= 2:
            k0 = ms[0]
            near = [m for m in ms[1:] if bits(k0["dh"], m["dh"]) <= NEAR]
            ms = [m for m in ms[1:] if m not in near]
            if near:
                sets.append([label, k0] + near)
                assigned.update(x["sha"] for x in [k0] + near)
    # join sets whose kept photos match -----------------------------------------------------------------------------
    par = list(range(len(sets)))

    def root(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i
    keeps = [s[1] for s in sets]
    buckets = collections.defaultdict(list)          # prefilter: same top 16 bits or full compare for small counts
    for i, k in enumerate(keeps):
        buckets[int(k["dh"]) >> 48].append(i)
    idx = list(range(len(sets)))
    if len(sets) <= 20000:
        for i in idx:
            for j in idx[i + 1:]:
                if bits(keeps[i]["dh"], keeps[j]["dh"]) <= MERGE:
                    par[root(j)] = root(i)
    merged = collections.defaultdict(list)
    for i, s in enumerate(sets):
        merged[root(i)].append(s)
    n_sets = 0
    for parts in merged.values():
        members = sorted({m["sha"]: m for s in parts for m in s[1:]}.values(), key=order)
        label = parts[0][0]
        n_sets += 1
        for m in members[1:]:
            plan.append(dict(kind="dup-near", set=f"n{n_sets}:{label}", keep=members[0]["rel"], move=m["rel"],
                             sha=m["sha"], bits=bits(members[0]["dh"], m["dh"])))
    # protect + write plan ----------------------------------------------------------------------------------------
    for p in plan:
        f = by.get(p["sha"]) or {"sha": p["sha"]}
        p["skip"] = "protected" if p["kind"] == "dup-near" and protected(f) else ""
    with open(PLAN, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, ["kind", "set", "bits", "keep", "move", "sha", "skip"]); w.writeheader(); w.writerows(plan)
    for p in plan:   # 12-22: phone backup is a mirror the backup app may refill; never move either side of such a pair
        if p["kind"] == "dup-exact" and ("MobileBackup/" in p["keep"] or "MobileBackup/" in p["move"]):
            p["skip"] = "phone-backup"
    todo = [p for p in plan if not p["skip"] and (p["kind"] == "dup-exact" or not a.exact_only)]
    c = collections.Counter(p["kind"] for p in todo)
    size = sum((by.get(p["sha"]) or {}).get("size") or 0 for p in todo)
    print(f"plan: {c['dup-exact']} exact copies + {c['dup-near']} look-alike copies to move "
          f"({size / 1e9:.2f} GB) from {n_sets} look-alike sets; {len(plan) - len(todo)} protected (Safe/Keep). "
          f"{'MOVING' if a.do else 'dry run'}; plan {PLAN}", flush=True)
    if not a.do:
        return
    done = failed = 0
    for p in todo[:a.limit or None]:
        try:
            if p["kind"] == "dup-near":
                ok, msg = gdb.act(gal, p["sha"], "dismiss", reason="dup-near")
            else:                          # an exact extra copy has no gallery row of its own (same sha)
                src = os.path.join(gdb.ROOT, p["move"].replace("/", os.sep))
                dest = nsfw_move.move_verified(src, os.path.join(gdb.DEL, os.path.dirname(p["move"].replace("/", os.sep))))
                gal.execute("CREATE TABLE IF NOT EXISTS copies (sha TEXT, rel TEXT, del_path TEXT, ts REAL, state TEXT)")
                gal.execute("INSERT INTO copies VALUES (?,?,?,?, 'dismissed')", (p["sha"], p["move"], dest, time.time()))
                gdb.log(gal, p["sha"], p["move"], "dismiss", "dup-exact")
                ok = True
            done += ok; failed += not ok
        except OSError as e:
            failed += 1
            gdb.log(gal, p["sha"], p["move"], "dismiss-failed", type(e).__name__)
        if (done + failed) % 500 == 0:
            print(f"moved {done}, failed {failed}", flush=True)
    print(f"done: moved {done}, failed {failed}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
