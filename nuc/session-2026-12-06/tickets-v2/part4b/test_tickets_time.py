#!/usr/bin/env python3
"""test_tickets_time.py LIB_DIR - tests for part 4b (stopwatch, growth counters, note kinds, part-added lines).

Runs on a throwaway TICKETS_REPO in /tmp, never the live ~/nuc-homelab. PASS/FAIL per case; exit 1 on any FAIL.
"""
import datetime as dt
import importlib
import os
import pathlib
import sys
import tempfile

tmp = pathlib.Path(tempfile.mkdtemp(prefix="tickets-time-test-"))
os.environ["TICKETS_REPO"] = str(tmp)
sys.path.insert(0, sys.argv[1])
tl = importlib.import_module("tickets_lib")
tv = importlib.import_module("tickets_v2")
tt = importlib.import_module("tickets_time")
fails = 0


def check(label, ok):
    """Print PASS/FAIL for one case and count failures."""
    global fails
    print(("PASS " if ok else "FAIL ") + label)
    fails += 0 if ok else 1


def fake(history):
    """A ticket dict with just these History lines (the stopwatch reads nothing else)."""
    return {"history": history, "closed": False, "fields": {}}


T = tl.TZ
now = dt.datetime(2026, 12, 6, 18, 0, tzinfo=T)
t = fake(["Created: 2026-12-06", "Status: (2026-12-06 10:00) In Progress", "Status: (2026-12-06 11:00) Blocked: wait",
          "Status: (2026-12-06 13:00) In Progress", "Closed: (2026-12-06 14:30) done"])
tm = tt.timing(t, now)
check("total = start to close (4h30)", tm["total_min"] == 270)
check("working pauses while Blocked (1h + 1h30)", tm["work_min"] == 150)
check("closed ticket not running", tm["running"] is False)

t = fake(["Part: (2026-12-06 16:00) 1/3 started"])
tm = tt.timing(t, now)
check("part start starts the clock and it runs to now", tm["total_min"] == 120 and tm["work_min"] == 120 and tm["running"])
check("never started = zeros", tt.timing(fake(["Created: 2026-12-06"]), now)["total_min"] == 0)
check("date-only stamps count as noon", tt.timing(fake(["Status: (2026-12-06) In Progress"]), now)["total_min"] == 360)

g = tt.growth(fake(["Review [ui]: (2026-12-06 09:00) before start, not counted",
                    "Status: (2026-12-06 10:00) In Progress",
                    "Review [ui]: (2026-12-06 10:05) bigger rows", "Review [security]: (2026-12-06 10:06) csp",
                    "Review: (2026-12-06) (2026-12-06 Jason) more scope", "Part: (2026-12-06 10:10) added 7/7: x",
                    "Review: (2026-12-06 10:11) plain note, not counted"]))
check("growth counts kinds after start only", g["ui"] == 1 and g["security"] == 1)
check("growth counts Jason scope notes and added parts", g["jason"] == 1 and g["parts"] == 1 and g["total"] == 4)
check("fmt", tt.fmt(45) == "45m" and tt.fmt(90) == "1h 30m" and tt.fmt(60 * 30) == "1d 6h")

# Writers: stamps with minutes, note kinds, part-added History line
n = tl.new("P2", "UI", "Stopwatch test ticket", area="NUC")
tl.set_status(n, "In Progress")
tl.note(n, "bigger buttons", "ui")
tv.part_add(n, "extra step after start")
h = tl.read(n)["history"]
check("status line has minutes", any(x.startswith("Status: (") and len(x.split(")")[0]) == len("Status: (2026-12-06 20:15") for x in h))
check("kind note written as Review [ui]", any(x.startswith("Review [ui]: (") for x in h))
check("part_add writes a Part added line", any(x.startswith("Part: (") and " added 1/1: extra step" in x for x in h))
gg = tt.growth(tl.read(n))
check("live writers feed growth (ui 1 + parts 1)", gg["ui"] == 1 and gg["parts"] == 1)
try:
    tl.note(n, "x", "bogus")
    check("bad kind refused", False)
except tl.TicketError:
    check("bad kind refused", True)
check("master sums tickets", tt.master([tl.read(n), tl.read(n)]) == 2 * gg["total"])

print("ALL PASS" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
