#!/usr/bin/env python3
"""test_ticket_rejudge.py LIB_DIR - tickets_lib.rejudge / restore and results()['prev'] (2026-12-08, trophy
re-judge with arrows). Throwaway TICKETS_REPO in a temp folder, never the real tickets.
Run: python3 test_ticket_rejudge.py ~/nuc-homelab/bin   -> "ALL PASS" or the failing checks."""
import importlib
import os
import pathlib
import sys
import tempfile

LIB = pathlib.Path(sys.argv[1]).expanduser().resolve()
ok = True


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print("PASS" if cond else "FAIL", name, "" if cond else info)


def refused(f, *a):
    try:
        f(*a)
        return False
    except Exception as e:  # noqa: BLE001
        return type(e).__name__ == "TicketError"


with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    (d / "tickets" / "closed").mkdir(parents=True)
    os.environ["TICKETS_REPO"] = str(d)
    sys.path.insert(0, str(LIB))
    tl = importlib.import_module("tickets_lib")
    tb = importlib.import_module("ticket_brief")
    name = tl.new("P3", "DOC", "Rejudge test ticket", issue="made by test_ticket_rejudge.py")
    tl.add_result(name, "good", "security", "Ports closed and checked.")
    tl.add_result(name, "good", "speed", "Page loads faster.", score=88, measured=True)
    tl.add_result(name, "good", "data", "Backups run nightly.")
    tl.set_judged(name, 1, 85, "Closed note shows the scan.")
    r = tl.results(tl.read(name))
    check("start: badge 1 judged 85, no prev", r[0]["score"] == 85 and "prev" not in r[0], r[0])
    d0 = tb.digest(tl.read(name)) if hasattr(tb, "digest") else None

    check("rejudge returns the kept score", tl.rejudge(name, 1) == 85)
    r = tl.results(tl.read(name))
    check("rejudge: badge 1 unscored, prev 85 + reason kept", r[0]["score"] is None and r[0]["prev"] == 85
          and r[0]["prev_why"] == "Closed note shows the scan.", r[0])
    check("rejudge: other badges untouched", r[1]["score"] == 88 and r[1]["source"] == "measured"
          and r[2]["score"] is None and "prev" not in r[2], r[1:])
    check("refuses a measured badge", refused(tl.rejudge, name, 2))
    check("refuses a badge that does not exist", refused(tl.rejudge, name, 9))
    check("refuses restore with no Prev", refused(tl.restore, name, 3))

    tl.set_judged(name, 1, 93, "A test run is named.")
    r = tl.results(tl.read(name))
    check("new score 93 with prev 85 (arrow up)", r[0]["score"] == 93 and r[0]["prev"] == 85, r[0])
    check("restore returns 85", tl.restore(name, 1) == 85)
    r = tl.results(tl.read(name))
    check("restored: 85 back with its reason, prev now 93 (arrow flips)", r[0]["score"] == 85
          and r[0]["why"] == "Closed note shows the scan." and r[0]["prev"] == 93, r[0])
    check("restore again: 93 back, prev 85", tl.restore(name, 1) == 93
          and tl.results(tl.read(name))[0]["prev"] == 85)
    hist = tl.read(name)["history"]
    check("one Prev line per swap, none piled up", sum(h.startswith("Prev:") for h in hist) == 1, hist)
    check("one Judge line for badge 1", sum(h.startswith("Judge:") for h in hist) == 1, hist)

    tl.rejudge(name, 1)   # pending (unscored) then restore: no swap line, just the old score back
    check("restore while waiting for a new score", tl.restore(name, 1) == 93
          and tl.results(tl.read(name))[0]["score"] == 93)
    if d0 is not None:
        check("digest ignores Prev / Judge / scores", tb.digest(tl.read(name)) == d0)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
