"""tagtree.py (2026-12-26): free, local tag tree + tag search over the photo tags (no download, no GPU, no paid app).

Ticket P2-API-jellyfin-music-photos-libraries-free-local, Plan step 2 ("free tag tree": rose -> flower -> plant).
Reads D:\\tools\\stag\\tags.db READ-ONLY (RAM++ tags, 78,041 files, 2026-11-26) and writes a NEW file
M:\\photo-convert\\tagtree.db (rebuilt whole each run; nothing else is touched, no photo is opened).

How parents are found (co-occurrence "subsumption", Sanderson & Croft 1999):
  B is a parent of A when at least --p (default 0.8) of the photos tagged A are also tagged B, and B is on more
  photos than A. Of all such B, the most specific one (fewest photos) is kept as THE parent, so chains form
  (e.g. rose -> flower -> plant). Tags on fewer than --min photos (default 5) are left out as noise.
  WordNet parents (the 12-21 design) were NOT used: nltk is not installed in any venv here (checked 2026-12-26,
  M:\\tools\\stag-venv: nltk False), and installing it is a package download that needs Jason's yes.
Search: every query word is a tag; it also matches all tags under it in the tree ("plant" finds rose photos);
  a photo must match every word. NSFW: files with a score >= 0.8 in tags.db (model nsfw) are left out of search
  unless --nsfw is given (Jason 12-21: NSFW kept apart).

Usage (any python 3.10+, stdlib only; run with -I):
  python -I tagtree.py build [--p 0.8] [--min 5]
  python -I tagtree.py tree TAG            # the chain up to the root and the tags directly under TAG
  python -I tagtree.py search WORD [WORD ...] [--limit 20] [--nsfw]
"""
import argparse, collections, os, sqlite3, sys, time

SRC = r"D:\tools\stag\tags.db"
OUT = r"M:\photo-convert\tagtree.db"


def src_conn():
    """Open tags.db read-only (mode=ro), so a bug here can never change the 11-26 index."""
    return sqlite3.connect("file:" + SRC.replace("\\", "/") + "?mode=ro", uri=True)


def nsfw_shas(c):
    """SHA-256 of files the NSFW model scored >= 0.8 (any tag row whose model name contains 'nsfw')."""
    q = "SELECT DISTINCT sha256 FROM tags WHERE lower(model) LIKE '%nsfw%' AND lower(tag) LIKE '%nsfw%' AND score >= 0.8"
    return {r[0] for r in c.execute(q)}


def build(p_min, n_min):
    """Count tags and tag pairs per photo, pick one parent per tag, write tagtree.db (via a temp file, then swap)."""
    t0 = time.time()
    c = src_conn()
    per_file = collections.defaultdict(set)
    for sha, tag in c.execute("SELECT sha256, lower(tag) FROM tags WHERE lower(model) NOT LIKE '%nsfw%'"):
        per_file[sha].add(tag)
    nsfw = nsfw_shas(c)
    count = collections.Counter(t for tags in per_file.values() for t in tags)
    keep = {t for t, n in count.items() if n >= n_min}
    pair = collections.Counter()
    for tags in per_file.values():
        ts = sorted(t for t in tags if t in keep)
        for i, a in enumerate(ts):
            for b in ts[i + 1:]:
                pair[(a, b)] += 1
    cand = collections.defaultdict(list)          # child -> [(parent files, parent, P(parent|child))]
    for (a, b), n in pair.items():
        for child, par in ((a, b), (b, a)):
            if count[par] > count[child] and n / count[child] >= p_min:
                cand[child].append((count[par], par, n / count[child]))
    parent = {ch: min(cs) for ch, cs in cand.items()}   # most specific broader tag
    tmp = OUT + ".new"
    if os.path.exists(tmp):
        os.replace(tmp, tmp + ".old")             # never delete: a stale temp is kept beside it
    o = sqlite3.connect(tmp)
    o.executescript("""
        CREATE TABLE tag (tag TEXT PRIMARY KEY, files INTEGER NOT NULL);
        CREATE TABLE parent (child TEXT PRIMARY KEY, parent TEXT NOT NULL, p REAL NOT NULL);
        CREATE TABLE photo_tag (sha256 TEXT NOT NULL, tag TEXT NOT NULL);
        CREATE TABLE nsfw (sha256 TEXT PRIMARY KEY);
        CREATE TABLE photo (sha256 TEXT PRIMARY KEY, path TEXT NOT NULL);
        CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);""")
    o.executemany("INSERT INTO tag VALUES (?,?)", [(t, count[t]) for t in keep])
    o.executemany("INSERT INTO parent VALUES (?,?,?)", [(ch, v[1], round(v[2], 3)) for ch, v in parent.items()])
    o.executemany("INSERT INTO photo_tag VALUES (?,?)", ((s, t) for s, ts in per_file.items() for t in ts if t in keep))
    o.executemany("INSERT INTO nsfw VALUES (?)", ((s,) for s in nsfw))
    o.executemany("INSERT OR IGNORE INTO photo VALUES (?,?)", c.execute("SELECT sha256, path FROM files"))
    o.executescript("CREATE INDEX pt_tag ON photo_tag(tag); CREATE INDEX pt_sha ON photo_tag(sha256);")
    o.executemany("INSERT INTO meta VALUES (?,?)", [("built", time.strftime("%Y-%m-%d %H:%M")), ("p", str(p_min)),
                                                     ("min", str(n_min)), ("source", SRC)])
    o.commit(); o.close(); c.close()
    if os.path.exists(OUT):
        os.replace(OUT, OUT + ".prev")            # previous build kept as .prev (copy-test-swap)
    os.replace(tmp, OUT)
    roots = len(keep) - len(parent)
    print(f"built {OUT}: files {len(per_file)}, tags kept {len(keep)} of {len(count)}, with parent {len(parent)}, "
          f"roots {roots}, nsfw files {len(nsfw)}, {time.time() - t0:.0f} s")


def out_conn():
    """Open the built tree read-only."""
    return sqlite3.connect("file:" + OUT.replace("\\", "/") + "?mode=ro", uri=True)


def children(o):
    """parent -> [children] map from the parent table."""
    m = collections.defaultdict(list)
    for ch, par in o.execute("SELECT child, parent FROM parent"):
        m[par].append(ch)
    return m


def below(tag, kids):
    """TAG plus every tag under it (loop-safe: a tag is visited once)."""
    seen, todo = set(), [tag]
    while todo:
        t = todo.pop()
        if t not in seen:
            seen.add(t); todo.extend(kids.get(t, []))
    return seen


def tree(tag):
    """Print TAG's chain up to its root and its direct children with photo counts."""
    o = out_conn(); tag = tag.lower()
    up = dict(o.execute("SELECT child, parent FROM parent"))
    n = dict(o.execute("SELECT tag, files FROM tag"))
    chain, t = [], tag
    while t in up and t not in chain:
        chain.append(t); t = up[t]
    chain.append(t)
    print(" -> ".join(f"{x} ({n.get(x, 0)})" for x in chain))
    for ch in sorted(children(o).get(tag, []), key=lambda x: -n.get(x, 0)):
        print(f"  {ch} ({n.get(ch, 0)})")


def search(words, limit, with_nsfw):
    """Print photos that match every word (each word = that tag or any tag under it)."""
    o = out_conn(); kids = children(o)
    hit = None
    for w in words:
        tags = below(w.lower(), kids)
        q = "SELECT DISTINCT sha256 FROM photo_tag WHERE tag IN (%s)" % ",".join("?" * len(tags))
        s = {r[0] for r in o.execute(q, sorted(tags))}
        hit = s if hit is None else hit & s
    hit = hit or set()
    if not with_nsfw:
        hit -= {r[0] for r in o.execute("SELECT sha256 FROM nsfw")}
    print(f"{len(hit)} photos")
    path = dict(o.execute("SELECT sha256, path FROM photo"))
    for sha in sorted(hit, key=lambda s: path.get(s, ""))[:limit]:
        print(" ", path.get(sha, sha))


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "tagtree").splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build"); b.add_argument("--p", type=float, default=0.8); b.add_argument("--min", type=int, default=5)
    t = sp.add_parser("tree"); t.add_argument("tag")
    s = sp.add_parser("search"); s.add_argument("words", nargs="+"); s.add_argument("--limit", type=int, default=20)
    s.add_argument("--nsfw", action="store_true")
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.p, a.min)
    elif a.cmd == "tree":
        tree(a.tag)
    else:
        search(a.words, a.limit, a.nsfw)


if __name__ == "__main__":
    sys.exit(main())
