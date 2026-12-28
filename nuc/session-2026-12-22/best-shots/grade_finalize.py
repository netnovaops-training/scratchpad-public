"""grade_finalize.py (2026-12-22): raw features (grades.db feat, from grade_scan.py) -> grades, letters, sets, tops.

Ticket P2-UI-best-shots-photo-grades-f-look. Cheap and re-runnable (no NAS reads): tune here, never re-scan.
Parts (0..1) and base weights (blueprint "Score"):
  sharp 0.30   ln(Laplacian var) mapped p5..p95 of the library
  aesthetic 0.30  LAION head on CLIP, mapped p5..p95
  light 0.15   1 - 0.4*off-mid - 0.4*clipping - 0.2*(range<60)
  subject 0.10 RAM++ (tags.db): 0.6*max conf + 0.4*min(1, n_tags/8)
  face 0.10    Phototag (read-only snapshot): 0.5*detector score + 0.5*min(1, face size / 12% of short side)
  camera 0.05  0.5 base, +0.25 ISO<=400, -0.25 ISO>3200, -0.25 <1 MP, +0.15 lens name
Subject-aware multipliers (Jason 12-21 "grades in all subjects"): macro/flowers sharp x1.5; landscape/water/sky
aesthetic x1.3 light x1.2; night light x0.3 sharp x0.8; portrait/selfie/group/kids/dog/cat face x1.5;
documents/screenshots/memes aesthetic x0.1 sharp x1.5. Caps: sharp part < 0.10 -> max 39 (blurry);
clipping > 0.60 -> max 54 (exposure).
Letters: per subject with >= 200 photos, else library-wide; targets A10 B30 C32 D18 F10 (tD=p10, tC=p28, tB=p60,
tA=p90), each clamped to default (85/70/55/40) +-12; thresholds saved in meta.
Sets: bursts = taken within 120 s AND CLIP cosine >= 0.90 (star around the best, cap 40).
Tops: per subject top 12; Comedy/Drama top 100 (0.6*mood + 0.4*score/100, C or better); Top 100 =
0.7*score/100 + 0.3*max(comedy, drama), max 8 per subject, max 1 per set; never NSFW, kids_remove candidates,
screenshots/documents/memes or ai-photos/.
Outputs: grades.db tables grade, sets, tops, meta; M:\\photo-convert\\grades.json (for the Jellyfin sync);
D:\\scratchpad\\nuc\\session-2026-12-22\\best-shots\\grade-report.md (report card).
Usage: M:\\tools\\stag-venv\\Scripts\\python.exe -I grade_finalize.py [--db PATH]
"""
import argparse, collections, json, math, os, sqlite3, sys, time

import numpy as np

WORK = r"M:\photo-convert"
DB = os.path.join(WORK, "grades.db")
EMB = os.path.join(WORK, "clip-emb")
SNAP = r"M:\phototag\data\dedup-snapshot.db"
TAGS = "file:D:/tools/stag/tags.db?mode=ro"
REPORT = r"D:\scratchpad\nuc\session-2026-12-22\best-shots\grade-report.md"
W = {"sharp": 0.30, "aesthetic": 0.30, "light": 0.15, "subject": 0.10, "face": 0.10, "camera": 0.05}
MULT = {"macro": {"sharp": 1.5, "aesthetic": 1.2, "light": 0.8}, "flowers": {"sharp": 1.5, "aesthetic": 1.2, "light": 0.8},
        "landscape": {"aesthetic": 1.3, "light": 1.2, "subject": 0.8}, "water": {"aesthetic": 1.3, "light": 1.2, "subject": 0.8},
        "sky": {"aesthetic": 1.3, "light": 1.2, "subject": 0.8}, "night": {"light": 0.3, "sharp": 0.8},
        "portrait": {"face": 1.5}, "selfie": {"face": 1.5}, "group": {"face": 1.5}, "kids": {"face": 1.5},
        "dog": {"face": 1.5}, "cat": {"face": 1.5},
        "documents": {"aesthetic": 0.1, "sharp": 1.5}, "screenshots": {"aesthetic": 0.1, "sharp": 1.5},
        "memes": {"aesthetic": 0.1, "sharp": 1.5}}
DEFAULT_T = {"A": 85, "B": 70, "C": 55, "D": 40}
NOT_TOP = {"screenshots", "documents", "memes"}
SCHEMA = """
DROP TABLE IF EXISTS grade; DROP TABLE IF EXISTS sets; DROP TABLE IF EXISTS tops;
CREATE TABLE grade (sha256 TEXT PRIMARY KEY, rel TEXT, score INTEGER, letter TEXT, subject TEXT, parts_json TEXT,
  reasons TEXT, taken REAL, comedy REAL, drama REAL, status TEXT, ts REAL);
CREATE TABLE sets (set_id INTEGER, sha256 TEXT, rank INTEGER, kind TEXT, PRIMARY KEY (sha256, kind));
CREATE INDEX sets_id ON sets(set_id, rank);
CREATE TABLE tops (list TEXT, rank INTEGER, sha256 TEXT, value REAL, PRIMARY KEY (list, rank));
CREATE TABLE IF NOT EXISTS jason_best (set_id INTEGER, sha256 TEXT, ts REAL);
"""


def clip01(x):
    return max(0.0, min(1.0, x))


def pct(vals, q):
    return float(np.percentile(np.asarray(vals, dtype=np.float64), q)) if len(vals) else 0.0


def load_emb():
    """sha -> embedding row (float32), from all shards."""
    out = {}
    if not os.path.isdir(EMB):
        return out
    for f in sorted(os.listdir(EMB)):
        if f.endswith(".npy"):
            E = np.load(os.path.join(EMB, f)).astype(np.float32)
            shas = open(os.path.join(EMB, f[:-4] + ".sha.txt")).read().split("\n")
            for s, e in zip(shas, E):
                out[s] = e
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    a = ap.parse_args()
    con = sqlite3.connect(a.db, timeout=60, isolation_level=None)
    con.row_factory = sqlite3.Row
    feats = [dict(r) for r in con.execute("SELECT * FROM feat WHERE status='ok' AND sha256 IS NOT NULL")]
    seen, rows = set(), []
    for f in feats:                       # one row per sha (byte-identical copies share a grade)
        if f["sha256"] not in seen:
            seen.add(f["sha256"]); rows.append(f)
    print(f"{len(rows)} unique graded photos (of {len(feats)} files)", flush=True)
    # side inputs ---------------------------------------------------------------------------------------------------
    t = sqlite3.connect(TAGS, uri=True)
    ram = {}
    shas = [r["sha256"] for r in rows]
    for i in range(0, len(shas), 500):
        ch = shas[i:i + 500]
        for sha, mx, n in t.execute(f"SELECT sha256, MAX(score), COUNT(*) FROM tags WHERE model LIKE 'ram_plus%' AND "
                                    f"score>=0.5 AND sha256 IN ({','.join('?' * len(ch))}) GROUP BY sha256", ch):
            ram[sha] = (mx, n)
    face = {}
    if os.path.exists(SNAP):
        s = sqlite3.connect(f"file:{SNAP}?mode=ro", uri=True)
        for path, det, w, h in s.execute("SELECT p.path, d.det_score, d.w, d.h FROM detections d JOIN photos p ON "
                                         "p.id=d.photo_id WHERE d.kind='face'"):
            prev = face.get(path)
            if not prev or det * max(w, h) > prev[0] * prev[1]:
                face[path] = (det, max(w, h))       # w/h are normalised: fraction of the frame
    kids = set()
    try:
        sys.path.insert(0, r"D:\scratchpad\nuc\session-2026-12-21\jellyfin-tags")
        import kids_remove
        kids = {k["sha256"] for k in kids_remove.candidates()}
    except Exception as e:
        print("kids list not loaded:", type(e).__name__, flush=True)
    # parts ---------------------------------------------------------------------------------------------------------
    for r in rows:   # v2 scans have sharp_tile (sharpest of 4x4 tiles); fall back to the whole-frame value
        r["sv"] = r.get("sharp_tile") if r.get("sharp_tile") is not None else r["sharp_v"]
    lv = [math.log(r["sv"] + 1) for r in rows]
    s_lo, s_hi = pct(lv, 5), pct(lv, 95)
    av = [r["aesthetic"] for r in rows]
    a_lo, a_hi = pct(av, 5), pct(av, 95)
    for r in rows:
        subj = json.loads(r["subjects_json"] or "[]")
        main_s = subj[0][0] if subj and subj[0][1] >= 0.25 else "general"
        if r["w"] and r["h"] and max(r["w"], r["h"]) / max(1, min(r["w"], r["h"])) >= 2.2:
            main_s = "panorama"
        if r["rel"].lower().startswith("ai-photos/"):
            main_s = "ai"
        r["subject"] = main_s
        p = {}
        p["sharp"] = clip01((math.log(r["sv"] + 1) - s_lo) / max(1e-6, s_hi - s_lo))
        p["aesthetic"] = clip01((r["aesthetic"] - a_lo) / max(1e-6, a_hi - a_lo))
        L = json.loads(r["light_json"] or "{}")
        clipping = L.get("clipL", 0) + L.get("clipH", 0)
        p["light"] = max(0.0, 1 - 0.4 * min(1, abs(L.get("mean", 118) - 118) / 118) - 0.4 * min(1, clipping / 0.30)
                         - 0.2 * (L.get("rng", 255) < 60))
        if r["sha256"] in ram:
            mx, n = ram[r["sha256"]]
            p["subject"] = 0.6 * mx + 0.4 * min(1, n / 8)
        if r["rel"] in face:
            det, frac = face[r["rel"]]
            p["face"] = 0.5 * det + 0.5 * min(1, frac / 0.12)
        ex = json.loads(r["exif_json"] or "{}")
        if ex:
            c = 0.5
            iso = ex.get("ISOSpeedRatings") or ex.get("PhotographicSensitivity")
            if isinstance(iso, (int, float)):
                c += 0.25 if iso <= 400 else (-0.25 if iso > 3200 else 0)
            if (r["px"] or 0) < 1_000_000:
                c -= 0.25
            if ex.get("LensModel"):
                c += 0.15
            p["camera"] = clip01(c)
        m = MULT.get(main_s, {})
        ws = {k: W[k] * m.get(k, 1.0) for k in p}
        score = round(100 * sum(ws[k] * p[k] for k in p) / sum(ws.values()))
        reasons = []
        if p["sharp"] < 0.10:
            score = min(score, 39); reasons.append("blurry")   # shown as "soft, no sharp detail" in the gallery
        if clipping > 0.60 and main_s != "night":
            score = min(score, 54); reasons.append("exposure")
        weak = sorted((v, k) for k, v in p.items() if k in ("sharp", "aesthetic", "light"))[0]
        if weak[0] < 0.35 and weak[1] not in reasons:
            reasons.append({"sharp": "soft focus", "aesthetic": "plain composition", "light": "poor light"}[weak[1]])
        r.update(score=score, parts={k: round(v, 3) for k, v in p.items()}, reasons=reasons)
    # letters (calibrated) ------------------------------------------------------------------------------------------
    def thresholds(scores):
        t_ = {"D": pct(scores, 10), "C": pct(scores, 28), "B": pct(scores, 60), "A": pct(scores, 90)}
        out, clamped = {}, False
        for k, v in t_.items():
            lo, hi = DEFAULT_T[k] - 12, DEFAULT_T[k] + 12
            out[k] = int(round(min(hi, max(lo, v))))
            clamped |= not (lo <= v <= hi)
        return out, clamped
    lib_t, lib_clamped = thresholds([r["score"] for r in rows])
    by_sub = collections.defaultdict(list)
    for r in rows:
        by_sub[r["subject"]].append(r["score"])
    sub_t = {s: thresholds(v)[0] for s, v in by_sub.items() if len(v) >= 200}
    for r in rows:
        T = sub_t.get(r["subject"], lib_t)
        sc = r["score"]
        r["letter"] = "A" if sc >= T["A"] else "B" if sc >= T["B"] else "C" if sc >= T["C"] else "D" if sc >= T["D"] else "F"
        if "blurry" in r["reasons"] and r["letter"] in "ABC":
            r["letter"] = "D"
        # 12-22 full-run sheet: per-subject curves gave receipts/screenshots/memes A's. Not photos -> max C.
        if r["subject"] in NOT_TOP and r["letter"] in "AB":
            r["letter"] = "C"
            if "not a photo" not in r["reasons"]:
                r["reasons"].append("not a photo")
    # write grades --------------------------------------------------------------------------------------------------
    con.executescript(SCHEMA)
    con.execute("BEGIN")
    con.executemany("INSERT INTO grade VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    [(r["sha256"], r["rel"], r["score"], r["letter"], r["subject"], json.dumps(r["parts"]),
                      ",".join(r["reasons"]), r["taken"], r["comedy"], r["drama"], "ok", time.time()) for r in rows])
    con.execute("INSERT OR REPLACE INTO meta VALUES ('thresholds', ?)",
                (json.dumps({"library": lib_t, "library_clamped": lib_clamped, "subjects": sub_t}),))
    con.execute("INSERT OR REPLACE INTO meta VALUES ('maps', ?)",
                (json.dumps({"sharp_ln_p5_p95": [s_lo, s_hi], "aesthetic_p5_p95": [a_lo, a_hi]}),))
    con.execute("COMMIT")
    # burst sets (look-alike shots taken seconds apart) ---------------------------------------------------------------
    emb = load_emb()
    by_sha = {r["sha256"]: r for r in rows}
    timed = sorted((r for r in rows if r["taken"] and r["sha256"] in emb), key=lambda r: r["taken"])
    used, sets_rows, sid = set(), [], 0
    for i, r in enumerate(timed):
        if r["sha256"] in used:
            continue
        group = [r]
        for q in timed[i + 1:]:
            if q["taken"] - r["taken"] > 120:
                break
            if q["sha256"] not in used and float(emb[r["sha256"]] @ emb[q["sha256"]]) >= 0.90:
                group.append(q)
        if len(group) < 2:
            continue
        best = max(group, key=lambda g: (g["score"], g["parts"]["sharp"], g["px"] or 0))
        group = [g for g in group if g is best or float(emb[best["sha256"]] @ emb[g["sha256"]]) >= 0.90][:40]
        if len(group) < 2:
            continue
        sid += 1
        for rank, g in enumerate(sorted(group, key=lambda g: (-g["score"], -g["parts"]["sharp"])), 1):
            used.add(g["sha256"]); sets_rows.append((sid, g["sha256"], rank, "burst"))
    con.execute("BEGIN")
    con.executemany("INSERT OR REPLACE INTO sets VALUES (?,?,?,?)", sets_rows)
    con.execute("COMMIT")
    set_of = {s: i for i, s, _, _ in sets_rows}
    # tops -------------------------------------------------------------------------------------------------------------
    # 12-22 full-run Top 100 sheet: the same group photo 7x (copies at other paths) and GIF frames/memes/wallpapers.
    # Tops now take only camera photos (EXIF Make/Model) and skip anything that looks like a photo already picked
    # (dhash <= 8 bits or CLIP cosine >= 0.92) or is in a picked burst set.
    def has_camera(r):
        ex = json.loads(r.get("exif_json") or "{}")
        return bool(ex.get("Make") or ex.get("Model"))
    ok = [r for r in rows if r["sha256"] not in kids and r["subject"] not in NOT_TOP | {"ai"} and has_camera(r)]

    def distinct(cand, n, per_sub_max=None, per_day_max=None):
        pick, embs, dhs, sets_seen, per_sub, per_day = [], [], [], set(), collections.Counter(), collections.Counter()
        for r in cand:
            s_ = set_of.get(r["sha256"])
            day = time.strftime("%Y-%m-%d", time.localtime(r["taken"])) if r.get("taken") else None
            if (s_ and s_ in sets_seen) or (per_sub_max and per_sub[r["subject"]] >= per_sub_max):
                continue
            if per_day_max and day and per_day[day] >= per_day_max:     # one event must not fill the list
                continue
            e = emb.get(r["sha256"])
            if e is not None and embs and float(np.max(np.stack(embs) @ e)) >= 0.92:
                continue
            if r.get("dhash") and any(bin(int(r["dhash"]) ^ int(d)).count("1") <= 8 for d in dhs):
                continue
            pick.append(r); sets_seen.add(s_); per_sub[r["subject"]] += 1
            if day:
                per_day[day] += 1
            if e is not None:
                embs.append(e)
            if r.get("dhash"):
                dhs.append(r["dhash"])
            if len(pick) == n:
                break
        return pick
    tops = []
    for subj in sorted(by_sub):
        if subj in NOT_TOP | {"ai"}:
            continue
        best = distinct(sorted((r for r in ok if r["subject"] == subj), key=lambda r: (-r["score"], -r["parts"]["sharp"])), 12)
        tops += [(f"subject:{subj}", k, r["sha256"], r["score"]) for k, r in enumerate(best, 1)]
    for mood in ("comedy", "drama"):
        cand = sorted((r for r in ok if r["letter"] in "ABC"), key=lambda r: -(0.6 * r[mood] + 0.4 * r["score"] / 100))
        pick = distinct(cand, 100)
        tops += [(mood, k, r["sha256"], round(0.6 * r[mood] + 0.4 * r["score"] / 100, 3)) for k, r in enumerate(pick, 1)]
    cand = sorted(ok, key=lambda r: -(0.7 * r["score"] / 100 + 0.3 * max(r["comedy"], r["drama"])))
    pick = distinct(cand, 100, per_sub_max=8, per_day_max=3)
    tops += [("top100", k, r["sha256"], round(0.7 * r["score"] / 100 + 0.3 * max(r["comedy"], r["drama"]), 3))
             for k, r in enumerate(pick, 1)]
    con.execute("BEGIN")
    con.executemany("INSERT OR REPLACE INTO tops VALUES (?,?,?,?)", tops)
    con.execute("COMMIT")
    # exports ----------------------------------------------------------------------------------------------------------
    json.dump([{"sha": r["sha256"], "rel": r["rel"], "letter": r["letter"], "score": r["score"], "subject": r["subject"]}
               for r in rows], open(os.path.join(WORK, "grades.json"), "w", encoding="utf-8"))
    hist = collections.Counter(r["letter"] for r in rows)
    lines = [f"# Best shots report card ({time.strftime('%Y-%m-%d %H:%M')})", "",
             f"Photos graded: {len(rows):,} unique (files read: {len(feats):,}). Letters: " +
             ", ".join(f"{k} {hist[k]:,} ({100 * hist[k] / max(1, len(rows)):.0f}%)" for k in "ABCDF"),
             f"Library thresholds: {lib_t}{' (clamped)' if lib_clamped else ''}. Burst sets: {sid:,}.", "",
             "| Subject | Photos | Average | A | B | C | D | F | Most common reason it lost points |",
             "|---|---|---|---|---|---|---|---|---|"]
    total_w = sum(len(v) for v in by_sub.values())
    overall = sum(sum(v) for v in by_sub.values()) / max(1, total_w)
    for subj, v in sorted(by_sub.items(), key=lambda x: -len(x[1])):
        rs = [r for r in rows if r["subject"] == subj]
        h = collections.Counter(r["letter"] for r in rs)
        why = collections.Counter(x for r in rs for x in r["reasons"]).most_common(1)
        lines.append(f"| {subj} | {len(rs):,} | {sum(v) / len(v):.0f} | " + " | ".join(str(h[k]) for k in "ABCDF") +
                     f" | {f'{why[0][0]} ({100 * why[0][1] / len(rs):.0f}%)' if why else '-'} |")
    letter = "A" if overall >= lib_t["A"] else "B" if overall >= lib_t["B"] else "C" if overall >= lib_t["C"] else "D" if overall >= lib_t["D"] else "F"
    lines += ["", f"Overall collection grade: {letter} (average score {overall:.0f})."]
    open(REPORT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines[:4]), flush=True)


if __name__ == "__main__":
    sys.exit(main())
