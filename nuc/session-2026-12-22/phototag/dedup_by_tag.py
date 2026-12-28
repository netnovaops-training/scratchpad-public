"""dedup_by_tag.py (2026-12-22): find duplicate photos INSIDE known groups only, never across the whole library.

Jason 2026-12-22: "Deduplication by grouping tags together by people ... you're only matching things that are alike
together and not matching a whole dataset." Order he asked for: named people first (Casey, Mom, Jason, Jason Stevens,
Roman, Ryan, ...), then named pets, then smaller scene sets (flowers etc.).

Why not dup_check.py: it found 0 groups on 2026-12-21 because tags.db paths are P:\\ paths the background process
could not see (every isfile() was False). This script reads files straight from the NAS share Phototag indexes, and
joins scene tags by SHA-256 of the bytes, so stale paths do not matter.

Per group (one name, one pet, or one scene tag):
- exact copies: same size first, then identical SHA-256.
- near copies: 64-bit difference hash (dHash) within Hamming distance NEAR (bursts, re-saves, resizes).
  Only pairs inside the group are compared.
Keep pick per set: most pixels, then biggest file, then oldest mtime, then shortest path.
READ-ONLY: deletes nothing. Output M:\\photo-convert\\dedup\\dedup-sets.csv + summary.txt.
Inputs: Phototag DB snapshot (M:\\phototag\\data\\dedup-snapshot.db, made with sqlite backup()), tags.db read-only.
Usage: py -3 -I dedup_by_tag.py [--scene-max 400]
"""
import argparse, collections, csv, hashlib, os, sqlite3, sys, time

from PIL import Image, ImageOps

ROOT = r"\\192.168.1.68\home\Photos"
SNAP = r"M:\phototag\data\dedup-snapshot.db"
TAGS = "file:D:/tools/stag/tags.db?mode=ro"
OUT = r"M:\photo-convert\dedup"
NEAR = 6            # dHash bits that may differ for a "near copy"
SCENE_MIN = 0.80    # RAM++ score for a scene tag to count
SKIP_SCENE = {"person", "man", "woman", "girl", "boy", "child", "baby", "face", "selfie", "smile", "people", "dog",
              "cat", "pet", "animal", "photo", "picture", "image", "indoor", "outdoor", "white", "black", "stand",
              "sit", "hand", "wear", "shirt", "hair", "floor", "wall", "room", "night", "day", "close-up", "screenshot"}


def dhash(im):
    g = ImageOps.exif_transpose(im).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    px = list(g.getdata())
    v = 0
    for r in range(8):
        for c in range(8):
            v = (v << 1) | (px[r * 9 + c] > px[r * 9 + c + 1])
    return v


def info(rel, cache):
    """sha256, dhash, pixels for one file; cached in a small sqlite so a re-run is instant."""
    row = cache.execute("SELECT sha, dh, px FROM f WHERE rel=?", (rel,)).fetchone()
    if row:
        return row
    p = os.path.join(ROOT, rel.replace("/", "\\"))
    with open(p, "rb") as f:
        data = f.read()
    sha = hashlib.sha256(data).hexdigest()
    import io
    im = Image.open(io.BytesIO(data))
    px = im.size[0] * im.size[1]          # full size, before draft() shrinks the decode
    im.draft("L", (256, 256))
    dh = dhash(im)
    cache.execute("INSERT OR REPLACE INTO f VALUES (?,?,?,?)", (rel, sha, str(dh), px))
    return sha, str(dh), px


def sets_in(group, meta):
    """Union-find over exact (same sha) and near (dHash) pairs inside one group. Returns lists of photo ids."""
    ids = [i for i in group if i in meta]
    parent = {i: i for i in ids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    kind = {}
    by_sha = collections.defaultdict(list)
    for i in ids:
        by_sha[meta[i]["sha"]].append(i)
    for same in by_sha.values():
        for j in same[1:]:
            parent[find(j)] = find(same[0]); kind[find(same[0])] = "exact"
    for a in range(len(ids)):
        ha = int(meta[ids[a]]["dh"])
        for b in range(a + 1, len(ids)):
            if bin(ha ^ int(meta[ids[b]]["dh"])).count("1") <= NEAR:
                parent[find(ids[b])] = find(ids[a])
    out = collections.defaultdict(list)
    for i in ids:
        out[find(i)].append(i)
    res = []
    for s in out.values():
        if len(s) > 1:
            exact = len({meta[i]["sha"] for i in s}) < len(s)
            near = len({meta[i]["sha"] for i in s}) > 1
            res.append((s, "exact" if exact and not near else "near" if not exact else "exact+near"))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene-max", type=int, default=400, help="only scene tags with at most this many photos")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    con = sqlite3.connect(f"file:{SNAP}?mode=ro", uri=True)
    photos = {r[0]: (r[1], r[2], r[3]) for r in con.execute(
        "SELECT id, path, size, mtime FROM photos WHERE status='ok' AND kind='photo'")}
    groups = []  # (order, label, set of photo ids)
    for kind, order in (("face", 0), ("pet", 1)):
        g = collections.defaultdict(set)
        for name, pid in con.execute(
                "SELECT i.name, d.photo_id FROM identities i JOIN assignments a ON a.identity_id=i.id "
                "JOIN detections d ON d.id=a.detection_id WHERE i.kind=? AND a.source IN ('accepted','auto')", (kind,)):
            if pid in photos:
                g[name].add(pid)
        for name, ids in sorted(g.items(), key=lambda x: -len(x[1])):
            groups.append((order, f"{'person' if kind == 'face' else 'pet'}: {name}", ids))
    cache = sqlite3.connect(os.path.join(OUT, "hash-cache.db"))
    cache.execute("CREATE TABLE IF NOT EXISTS f (rel TEXT PRIMARY KEY, sha TEXT, dh TEXT, px INTEGER)")
    meta, t0, errs = {}, time.time(), 0
    todo = sorted(photos)
    for n, pid in enumerate(todo, 1):
        rel, size, mtime = photos[pid]
        try:
            sha, dh, px = info(rel, cache)
            meta[pid] = dict(rel=rel, size=size, mtime=mtime, sha=sha, dh=dh, px=px)
        except Exception:
            errs += 1
        if n % 250 == 0:
            cache.commit()
            print(f"hashed {n}/{len(todo)} errors {errs} {round(time.time() - t0)}s", flush=True)
    cache.commit()
    # scene groups: RAM++ tags joined by sha (works whatever the old path was)
    t = sqlite3.connect(TAGS, uri=True)
    sha2pid = collections.defaultdict(list)
    for pid, m in meta.items():
        sha2pid[m["sha"]].append(pid)
    sg = collections.defaultdict(set)
    for sha, tag in t.execute("SELECT sha256, tag FROM tags WHERE model LIKE 'ram_plus%' AND score>=?", (SCENE_MIN,)):
        if tag in SKIP_SCENE:
            continue
        for pid in sha2pid.get(sha, ()):
            sg[tag].add(pid)
    for tag, ids in sorted(sg.items(), key=lambda x: len(x[1])):
        if 2 <= len(ids) <= a.scene_max:
            groups.append((2, f"scene: {tag}", ids))
    groups.sort(key=lambda g: (g[0], -len(g[2]) if g[0] < 2 else len(g[2])))
    # 12-22 fix after the first run: union-find chained look-alikes (A~B, B~C) into sets of up to 86, and one photo
    # sat in sets under several groups (Casey AND Mom), double counting extras (4,384 reported, 2,740 real). Now:
    # a photo joins at most one set (first group wins: people, then pets, then scenes), and every member must be
    # within NEAR bits of the set's kept photo (star, not chain); members that fail fall out of the set.
    seen_sets, rows, summ, assigned = set(), [], [], set()
    meta_by_rel = {m["rel"]: m for m in meta.values()}
    for order, label, ids in groups:
        found = 0
        for s, how in sets_in([i for i in ids if i not in assigned], meta):
            s.sort(key=lambda i: (-meta[i]["px"], -meta[i]["size"], meta[i]["mtime"], len(meta[i]["rel"])))
            k0 = int(meta[s[0]]["dh"])
            s = [s[0]] + [i for i in s[1:] if meta[i]["sha"] == meta[s[0]]["sha"]
                          or bin(k0 ^ int(meta[i]["dh"])).count("1") <= NEAR]
            if len(s) < 2:
                continue
            assigned.update(s)
            seen_sets.add(frozenset(s)); found += 1
            for k, i in enumerate(s):
                rows.append(dict(group=label, set=len(seen_sets), how=how, keep="yes" if k == 0 else "no",
                                 path=meta[i]["rel"], size=meta[i]["size"], pixels=meta[i]["px"]))
        if found:
            summ.append((label, len(ids), found))
    # 12-22: one shot can still be split across groups (32 copies under Grandma, 24 more of the same photo under Casey,
    # where her face was not matched). Join sets whose KEPT photos are the same bytes or within MERGE bits; the
    # joined set keeps the better of the two keeps (same order as above). MERGE is tighter than NEAR on purpose.
    MERGE = 4
    sets = collections.OrderedDict()
    for r in rows:
        sets.setdefault(r["set"], []).append(r)
    keep = {sid: m[0] for sid, m in sets.items()}
    k_sha = {sid: meta_by_rel[k["path"]]["sha"] for sid, k in keep.items()}
    k_dh = {sid: int(meta_by_rel[k["path"]]["dh"]) for sid, k in keep.items()}
    par = {sid: sid for sid in sets}

    def root(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    ids_ = list(sets)
    for a_ in range(len(ids_)):
        for b_ in range(a_ + 1, len(ids_)):
            x, y = ids_[a_], ids_[b_]
            if k_sha[x] == k_sha[y] or bin(k_dh[x] ^ k_dh[y]).count("1") <= MERGE:
                par[root(y)] = root(x)
    merged = collections.OrderedDict()
    for sid in ids_:
        merged.setdefault(root(sid), []).extend(sets[sid])
    rows = []
    for n_, (sid, members) in enumerate(merged.items(), 1):
        members.sort(key=lambda r: (-r["pixels"], -r["size"], r["path"].count("/"), len(r["path"])))
        for k, r in enumerate(members):
            r.update(set=n_, keep="yes" if k == 0 else "no")
            rows.append(r)
    seen_sets = set(range(len(merged)))
    with open(os.path.join(OUT, "dedup-sets.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["group", "set", "how", "keep", "path", "size", "pixels"]); w.writeheader(); w.writerows(rows)
    extra = [r for r in rows if r["keep"] == "no"]
    lines = [f"photos hashed {len(meta)} (errors {errs}); groups checked {len(groups)}; sets {len(seen_sets)}; "
             f"extra copies {len(extra)}; {round(sum(r['size'] for r in extra) / 1e9, 2)} GB"]
    lines += [f"{lab}: {n} photos, {k} sets" for lab, n, k in summ]
    open(os.path.join(OUT, "summary.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines[:40]), flush=True)


if __name__ == "__main__":
    sys.exit(main())
