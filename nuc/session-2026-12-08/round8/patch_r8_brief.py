"""patch_r8_brief.py - ticket_brief.py calls ticket_resolved.run() with the AI budget left over (round 8, 2026-12-08).
Adds --resolved-only (skip the brief AI queue, for the one-time closed-ticket backfill). Run on the NUC:
python3 patch_r8_brief.py ~/nuc-homelab/bin/ticket_brief.py"""
import sys

p = sys.argv[1]
s = open(p).read()
R = [
    ('Round 6b (12-08, Jason: "in-depth like it was")',
     'Round 8 (12-08): after the brief queue, the AI budget left goes to ticket_resolved.run() (the "Resolved" note for\n'
     'closed tickets); --resolved-only skips the brief queue (one-time backfill). Cron every 10 min, --max 20.\n'
     'Round 6b (12-08, Jason: "in-depth like it was")'),
    ('    mx = int(a[a.index("--max") + 1]) if "--max" in a else 20\n',
     '    mx = int(a[a.index("--max") + 1]) if "--max" in a else 20\n    only_res = "--resolved-only" in a\n'),
    ('        if b.get("source") != "ai" or b.get("hash") != digest(t):\n',
     '        if not only_res and (b.get("source") != "ai" or b.get("hash") != digest(t)):\n'),
    ('    key = gw_key() if todo else ""\n',
     '    import ticket_resolved as tr\n    res_q = tr.todo(tix)\n    key = gw_key() if todo or res_q else ""\n'),
    ('    if not key and todo:\n', '    if not key and (todo or res_q):\n'),
    ('    FAILS.write_text(json.dumps(failed))\n    log(f"rules {made_r}, ai {made_a}, failed {fails}, skipped (failed < 6 h ago) {skipped}, "\n'
     '        f"waiting {max(0, len(todo) - made_a)}")\n',
     '    FAILS.write_text(json.dumps(failed))\n'
     '    rm = rf = rs = 0\n    rw = len(res_q)\n'
     '    if res_q and net < 3 and tried < mx:\n        rm, rf, rs, rw = tr.run(tix, key, mx - tried)\n'
     '    log(f"rules {made_r}, ai {made_a}, failed {fails}, skipped (failed < 6 h ago) {skipped}, "\n'
     '        f"waiting {max(0, len(todo) - made_a)}; resolved {rm}, failed {rf}, skipped {rs}, waiting {rw}")\n'),
]
for old, new in R:
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
open(p, "w").write(s)
print("patched")
