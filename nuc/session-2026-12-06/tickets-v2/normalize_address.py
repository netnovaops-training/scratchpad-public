#!/usr/bin/env python3
"""normalize_address.py - tidy the tree after the model pass. Dry run unless --apply.

The model often used a file name as level 2 ("Backups > unified_backup.py"), so most branches held one ticket.
Rule: inside each level-1 group, merge level-2 names case-insensitively (kopia/Kopia), then any level-2 branch with
fewer than MIN tickets is folded up into its level-1 group. Site addresses (example.com > app) are kept as-is.
OUTCOME: see README.md in D:/scratchpad/nuc/session-2026-12-06/tickets-v2/.
"""
import collections
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path.home() / "nuc-homelab" / "bin"))
import tickets_lib as tl  # noqa: E402
import tickets_v2 as tv  # noqa: E402

MIN = 3
ts = [t for t in tl.all_tickets() if tv.address(t)]
canon, count = {}, collections.Counter()
for t in ts:
    a = tv.address(t)
    if len(a) >= 2:
        key = (a[0], a[1].lower())
        canon.setdefault(key, a[1])
        count[key] += 1
changes = []
for t in ts:
    a = tv.address(t)
    if a[0] == "example.com" or len(a) < 2:
        # site: keep a 3rd level only when it is a real page path ("/admin/people"), not a file or a word
        new = (a[:3] if len(a) > 2 and a[2].startswith("/") else a[:2]) if a[0] == "example.com" else a
    else:
        key = (a[0], a[1].lower())
        new = [a[0], canon[key]] if count[key] >= MIN else [a[0]]
    if new != a:
        changes.append((t["name"], " > ".join(a), " > ".join(new)))
for c in changes[:15]:
    print("\t".join(c))
if "--apply" in sys.argv:
    for name, _, new in changes:
        tv.set_address(name, new)
print(f"{'applied' if '--apply' in sys.argv else 'DRY RUN'}: {len(changes)} of {len(ts)} addresses change")
