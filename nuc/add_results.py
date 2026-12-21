#!/usr/bin/env python3
"""add_results.py < results.json - write "Result:" History lines (the six badges + decals), 2026-12-08.

Jason 2026-12-08 said yes to result badges with decals. Line format (part 5/8 of P2-UI-one-ticket-app-beta reads it):
    - Result: (YYYY-MM-DD HH:MM) <good|was-bad|left> #<kind> <one sentence>
kinds (decals): security shield, speed bolt, reliability ring, money coin, data box, ux page. Up to 6 per ticket.
Uses tickets_lib's own lock, History writer and index rebuild (same path as `tickets.py note`), until part 5 adds a
`tickets.py result` command. Input: {"TICKET-NAME": [["good", "security", "text"], ...], ...}. Refuses bad values.
"""
import json
import re
import sys

sys.path.insert(0, "/home/user/nuc-homelab/bin")
import tickets_lib as tl  # noqa: E402

STATES = ("good", "was-bad", "left")
KINDS = ("security", "speed", "reliability", "money", "data", "ux")
spec = json.load(sys.stdin)
for name, rows in spec.items():
    if len(rows) > 6:
        sys.exit(f"{name}: at most 6 results, got {len(rows)}")
    for st, kind, text in rows:
        if st not in STATES or kind not in KINDS or not text.strip():
            sys.exit(f"{name}: bad result {st!r} {kind!r}")
with tl.locked():
    for name, rows in spec.items():
        t = tl.read(name)
        text = t["text"]
        for st, kind, msg in rows:
            msg = re.sub(r"\s+", " ", msg).strip()
            text = tl._add_history(text, f"Result: ({tl.stamp()}) {st} #{kind} {msg}")
        tl.write(t["path"], text)
        print(f"{name}: {len(rows)} result(s)")
    tl.build_index()
