#!/usr/bin/env python3
"""backfill_scores.py [--write] - give the existing Result lines (written before 12-08 trophies) their measured score
where one exists: `#security` -> `#security:61m`. Lines that already have a score, and kinds without a measurement
(reliability, money, data), are left alone (never invented). Dry run by default; --write changes the files under the
tickets lock. Run on the NUC."""
import re
import sys

sys.path.insert(0, "/home/user/nuc-homelab/bin")
import badge_score  # noqa: E402
import tickets_lib as tl  # noqa: E402

LINE = re.compile(r"^(- Result: \(\d{4}-\d{2}-\d{2} \d{2}:\d{2}\) (?:good|was-bad|left) #)(security|speed|ux) ", re.M)
write = "--write" in sys.argv
with tl.locked():
    for t in tl.all_tickets(closed=True):
        if "- Result: " not in t["text"]:
            continue
        cache = {}

        def sub(m):
            k = m.group(2)
            if k not in cache:
                cache[k] = badge_score.measured(t, k)
            return m.group(0) if cache[k] is None else f"{m.group(1)}{k}:{cache[k]}m "
        new = LINE.sub(sub, t["text"])
        if new != t["text"]:
            print(t["name"], {k: v for k, v in cache.items()})
            if write:
                tl.write(t["path"], new)
    if write:
        tl.build_index()
print("written" if write else "dry run (add --write)")
