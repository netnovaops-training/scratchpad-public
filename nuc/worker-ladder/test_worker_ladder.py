#!/usr/bin/env python3
"""Tests for worker_ladder.py: the rules check and the climb (no AI call; ask() and the key are stubbed).

Run on the NUC: cd ~/nuc-homelab/bin && python3 test_worker_ladder.py
OUTCOME 2026-12-10 (autopilot): written with step 1; all PASS before the first commit.
"""
import worker_ladder as w

T = "edit bin/tickets.py and the Caddyfile.nuc"
GOOD = ["Open bin/tickets.py in an editor", "Run the tests now please", "Check Caddyfile.nuc validates cleanly"]
fails = 0


def eq(label, got, want):
    """Print PASS/FAIL for one case and count failures."""
    global fails
    ok = got == want
    fails += not ok
    print(("PASS " if ok else "FAIL ") + label + ("" if ok else f": got {got!r}, want {want!r}"))


eq("good draft passes", w.check(GOOD, T), "")
eq("too few steps", w.check(GOOD[:1], T), "need 3-6 steps, got 1")
eq("invented file", w.check(["Open bin/other.py in an editor"] + GOOD[1:], T),
   "step 1 names 'bin/other.py', which is not in the ticket")
eq("step too short", w.check(["Do it"] + GOOD[1:], T), "step 1 has 2 words")
eq("not a list", w.check({"a": 1}, T), "need 3-6 steps, got dict")
try:
    w.ticket_text("../../etc/passwd")
    eq("bad name refused", "accepted", "refused")
except SystemExit:
    eq("bad name refused", "refused", "refused")

# Climb: a bad local answer must not save a draft, and the off rungs are only logged as skipped.
w.tb.gw_key = lambda: "stub"
w.ticket_text = lambda name: T
w.ask = lambda model, text, key: (["too short"], model)
eq("bad answer climbs to nothing", w.run("P2-BAK-x", dry=True), None)
w.ask = lambda model, text, key: (GOOD, model)
eq("good answer stops at local", (w.run("P2-BAK-x", dry=True) or {}).get("rung"), "local")
raise SystemExit(1 if fails else 0)
