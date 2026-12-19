#!/usr/bin/env python3
"""restore_drill.py - photo library ticket (P1-BAK-photo-library-everything-p-nas-pictures): Verification Gate.

Run ON the NAS (python 3.8):
    python3 ~/t1014/restore_drill.py OPS.jsonl:JOURNAL.jsonl[:N] [...] --out /volume1/homes/jay/_restore-drill-YYYY-MM-DD

What it proves, without touching the library or the hold folder (both are only read):
  1. Count check, every journaled ok move: the held file (dst) exists, the original path (src) is still empty,
     the held size equals the size planned in the ops file, and the keeper ("need") still exists.
  2. Restore drill, a random sample of N per journal: copy the held file to OUT/<src path minus /volume1/>,
     then SHA-256 the restored copy and the held file (must match = the restore is byte-exact).
     For hold-dupe lines also hash the keeper: it must match too (proves the held file really was a duplicate).
     For hold-raw lines the keeper is a different file (the JPG); only its presence is checked.
Writes OUT/drill-report.json and prints one summary line per journal. Never deletes anything; OUT is left for
Jason to look at (remove it himself when done). Random seed is fixed (20261201) so a rerun picks the same sample.

OUTCOME 2026-12-01 (autopilot): written for the ticket's Verification Gate ("restore drill of what changed");
results are recorded on the ticket's History line of the same day.
"""
import hashlib
import json
import os
import random
import shutil
import sys


def sha256(path):
    """Return the hex SHA-256 of a file, read in 1 MiB blocks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load(path):
    """Read a JSON-lines file into a dict keyed by the record's n."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                out[r["n"]] = r
    return out


def drill(ops_path, journal_path, n_sample, out_root, rng):
    """Count-check every ok move of one journal, then restore-copy and hash a sample of n_sample."""
    ops = load(ops_path)
    jour = [r for r in load(journal_path).values() if r.get("ok")]
    res = {"journal": os.path.basename(journal_path), "ok_moves": len(jour), "count_errors": [], "sample": []}
    for r in jour:
        o = ops.get(r["n"], {})
        problems = []
        if not os.path.isfile(r["dst"]):
            problems.append("held file missing")
        elif o.get("size") is not None and os.path.getsize(r["dst"]) != o["size"]:
            problems.append("held size differs from plan")
        if os.path.lexists(r["src"]):
            problems.append("original path taken again")
        if o.get("need") and not os.path.isfile(o["need"]):
            problems.append("keeper missing")
        if problems:
            res["count_errors"].append({"n": r["n"], "src": r["src"], "problems": problems})
    for r in rng.sample(jour, min(n_sample, len(jour))):
        o = ops.get(r["n"], {})
        rel = r["src"].replace("/volume1/", "", 1)
        target = os.path.join(out_root, rel)
        row = {"n": r["n"], "src": r["src"], "act": o.get("act")}
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if os.path.lexists(target):
                raise FileExistsError(target)  # never overwrite inside OUT either
            shutil.copy2(r["dst"], target)
            held, restored = sha256(r["dst"]), sha256(target)
            row["restore_match"] = held == restored
            if o.get("act") == "hold-dupe" and o.get("need"):
                row["keeper_match"] = sha256(o["need"]) == held
            elif o.get("need"):
                row["keeper_present"] = os.path.isfile(o["need"])
        except Exception as e:  # report and carry on; nothing in the library is touched
            row["error"] = f"{type(e).__name__}: {e}"[:200]
        res["sample"].append(row)
    s = res["sample"]
    res["summary"] = {
        "sampled": len(s),
        "restore_match": sum(1 for x in s if x.get("restore_match")),
        "keeper_match": sum(1 for x in s if x.get("keeper_match")),
        "keeper_checked": sum(1 for x in s if "keeper_match" in x),
        "keeper_present": sum(1 for x in s if x.get("keeper_present")),
        "errors": sum(1 for x in s if "error" in x),
        "count_errors": len(res["count_errors"]),
    }
    return res


def main(argv):
    """Parse OPS:JOURNAL[:N] pairs and --out, run each drill, write the report."""
    out_root = None
    specs = []
    it = iter(argv)
    for a in it:
        if a == "--out":
            out_root = next(it)
        else:
            specs.append(a)
    if not out_root or not specs:
        sys.exit(__doc__)
    if os.path.exists(out_root) and os.listdir(out_root):
        sys.exit(f"OUT {out_root} is not empty; pick a new folder")
    os.makedirs(out_root, exist_ok=True)
    rng = random.Random(20261201)
    report = []
    for spec in specs:
        parts = spec.split(":")
        n = int(parts[2]) if len(parts) > 2 else 50
        r = drill(parts[0], parts[1], n, out_root, rng)
        report.append(r)
        print(r["journal"], "ok_moves", r["ok_moves"], json.dumps(r["summary"]))
    with open(os.path.join(out_root, "drill-report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
