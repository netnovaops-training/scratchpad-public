#!/usr/bin/env python3
"""dupe_report.py - P1-BAK-photo-library: totals from nas_sha.py output (dupe-sha.jsonl). Run ON the NAS. Read-only.

For every hash seen more than once, picks the copy to KEEP by folder rank (Library first, the 11-24 verified master;
then MobileBackup, which the phone app keeps writing; then the rest), and counts the others as removable.
Prints: groups, removable files and GB per top folder, and which folder pairs overlap. Writes dupe-plan.tsv
(keep<TAB>remove) for a later, separate move step. Nothing is moved here.
Usage: python3 dupe_report.py dupe-sha.jsonl dupe-plan.tsv
OUTCOME: see the session README, "Photo library".
"""
import json
import sys
from collections import Counter, defaultdict

ROOT = "/volume1/homes/jay/Photos/"
RANK = ["Library", "MobileBackup", "PhotoLibrary", "Nikon", "2018"]


def top(p):
    """Top folder under Photos, or '(loose)' for files sitting at the top level."""
    rest = p[len(ROOT):] if p.startswith(ROOT) else p
    return rest.split("/", 1)[0] if "/" in rest else "(loose)"


def rank(p):
    """Lower = keep first; unknown folders after the known ones, loose files last."""
    t = top(p)
    return (RANK.index(t) if t in RANK else len(RANK) + (1 if t == "(loose)" else 0), len(p), p)


def main() -> int:
    """Group by hash, choose keepers, print totals, write the plan."""
    src, out = sys.argv[1], sys.argv[2]
    groups = defaultdict(list)
    errors = 0
    with open(src) as fh:
        for line in fh:
            r = json.loads(line)
            if str(r["h"]).startswith("ERROR"):
                errors += 1
                continue
            groups[(r["h"], r["s"])].append(r["p"])
    rm_n, rm_b, pairs = Counter(), Counter(), Counter()
    ng = 0
    with open(out, "w") as fo:
        for (h, s), ps in groups.items():
            if len(ps) < 2:
                continue
            ng += 1
            ps.sort(key=rank)
            keep = ps[0]
            for p in ps[1:]:
                rm_n[top(p)] += 1
                rm_b[top(p)] += s
                pairs[(top(keep), top(p))] += 1
                fo.write(f"{keep}\t{p}\n")
    print(f"hash errors {errors}; duplicate groups {ng}; removable {sum(rm_n.values())} files, "
          f"{sum(rm_b.values()) / 1e9:.1f} GB")
    print("removable by folder:")
    for t, n in rm_n.most_common():
        print(f"  {t:<16} {n:>7} files {rm_b[t] / 1e9:8.1f} GB")
    print("keep-folder <- copy-folder pairs:")
    for (a, b), n in pairs.most_common(12):
        print(f"  {a:<14} <- {b:<14} {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
