#!/usr/bin/env python3
"""patch_forget_lock.py - T1024 follow-up (2026-11-26): pin_forget checks the PIN and wipes in ONE lock block.

    python3 patch_forget_lock.py path/to/ownerpin.py      (edits in place; refuses if the old text is not there)

Why: the 11-26 security review (soundcheck, finding py:255) found pin_forget released _plock after _check and took
it again for the wipe without re-reading the record, so a change/forget+set landing in that gap could be wiped by a
check that never saw it (TOCTOU). Now _check and the wipe share one `with _plock, album._alock:` block, the same lock
order pin_change uses (so no new deadlock order).
OUTCOME: see the T1024 Review line of 2026-11-26 (sandbox suites + live swap result).
"""
import sys
from pathlib import Path

OLD = '''    with _plock:
        rec = _read(me)
        if not rec.get("verifier"):
            return album._err(404, "No PIN is set.")
        no = _check(me, rec, j.get("v"))     # T1024: the PIN itself, not only the session
        if no:
            return no
    with _plock, album._alock:
        n = 0
'''
NEW = '''    # T1024 follow-up (2026-11-26): check and wipe in ONE block (was two: a change landing between them got wiped
    # by a check that never saw it). Lock order _plock then _alock, as in pin_change.
    with _plock, album._alock:
        rec = _read(me)
        if not rec.get("verifier"):
            return album._err(404, "No PIN is set.")
        no = _check(me, rec, j.get("v"))     # T1024: the PIN itself, not only the session
        if no:
            return no
        n = 0
'''

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
if NEW in s:
    print("already patched")
    sys.exit(0)
if s.count(OLD) != 1:
    print("old text not found exactly once; nothing changed")
    sys.exit(1)
p.write_text(s.replace(OLD, NEW), encoding="utf-8")
print("patched", p)
