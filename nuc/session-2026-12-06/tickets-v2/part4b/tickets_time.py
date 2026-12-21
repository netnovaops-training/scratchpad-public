#!/usr/bin/env python3
"""tickets_time.py - ticket stopwatch and scope-growth counters (ticket v2, part 4b, 2026-12-06).

Jason's ask (12-06): every ticket shows two stopwatches, total time (start -> close, or now) and working time (paused
while the ticket is Blocked or waiting on him); counters of what was added after work started, by kind (UI, Feature,
Security, Design, Efficiency, Problem, plus his own scope notes); and one master "sub-step" counter across all
tickets, as a reminder of how much scope keeps growing.

Everything is read from the ticket's ## History lines, so nothing new is stored:
    Status: (2026-12-06 20:15) In Progress          start / resume work
    Status: (2026-12-06 21:00) Blocked: why          pause (also Open / Next)
    Part: (2026-12-06 21:05) 3/6 started             work activity (starts the clock if not started)
    Part: (2026-12-06 21:06) added 7/8: text         a part added; counted as a sub-step if work had started
    Review [ui]: (2026-12-06 21:10) text             a kind-tagged note (tickets.py note --kind ui)
    Review: (2026-12-06) (2026-12-06 Jason) text     Jason's own scope note (counted as kind "jason")
    Closed: (...) / Reopened: (...)                  stop / restart
Lines written before 12-06 20:00 carry a date only; they count as 12:00 that day, so old totals are rough.
OUTCOME: tests in test_tickets_time.py (sandbox copy, see D:/scratchpad/nuc/session-2026-12-06/tickets-v2/part4b).
"""
import datetime as dt
import re

import tickets_lib as tl

KINDS = ("ui", "feature", "security", "design", "efficiency", "problem")
_HEAD = re.compile(r"^(Status|Part|Review(?: \[(\w+)\])?|Closed|Reopened|Created):? ?\(?(\d{4}-\d{2}-\d{2})(?: (\d{2}):(\d{2}))?")
PAUSE = ("Blocked", "Open", "Next")


def _when(date, hh, mm):
    """History stamp -> aware datetime; a date-only stamp counts as noon (rough, see module doc)."""
    h, m = (int(hh), int(mm)) if hh else (12, 0)
    return dt.datetime.fromisoformat(date).replace(hour=h, minute=m, tzinfo=tl.TZ)


def events(t):
    """[(datetime, kind, text)] for each dated History line, in file order (oldest first)."""
    out = []
    for h in t["history"]:
        m = _HEAD.match(h)
        if m:
            head, k = m.group(1), m.group(2)
            out.append((_when(m.group(3), m.group(4), m.group(5)), head.split(" ")[0], k, h))
    return out


def timing(t, now=None):
    """{started, total_min, work_min, running}: minutes from first work to close/now, and minutes spent working.

    Working = time while the ticket is In Progress (or has part activity) and not Blocked/Open/Next; Closed stops it.
    """
    now = now or dt.datetime.now(tl.TZ)
    start = None
    working = False
    since = None
    work = 0.0
    end = None
    for when, head, _k, line in events(t):
        act = (head == "Status" and "In Progress" in line) or (head == "Part" and (" started" in line or " finished" in line)) \
            or head == "Reopened"
        pause = head == "Status" and any(f") {s}" in line for s in PAUSE)
        if act:
            if start is None:
                start = when
            end = None
            if not working:
                working, since = True, when
        elif pause and working:
            work += max(0.0, (when - since).total_seconds())
            working = False
        elif head == "Closed":
            if working:
                work += max(0.0, (when - since).total_seconds())
                working = False
            end = when
    if start is None:
        return {"started": None, "total_min": 0, "work_min": 0, "running": False}
    stop = end or now
    if working:
        work += max(0.0, (stop - since).total_seconds())
    return {"started": start.strftime("%Y-%m-%d %H:%M"), "total_min": round((stop - start).total_seconds() / 60),
            "work_min": round(work / 60), "running": end is None and working}


def growth(t):
    """Counts of what was added after work started: {ui: n, ..., jason: n, parts: n, total: n}."""
    tm = timing(t)
    out = {k: 0 for k in KINDS + ("jason", "parts")}
    if not tm["started"]:
        out["total"] = 0
        return out
    start = dt.datetime.fromisoformat(tm["started"]).replace(tzinfo=tl.TZ)
    for when, head, k, line in events(t):
        if when < start:
            continue
        if head == "Review" and k in KINDS:
            out[k] += 1
        elif head == "Review" and " Jason)" in line:
            out["jason"] += 1
        elif head == "Part" and " added " in line:
            out["parts"] += 1
    out["total"] = sum(out.values())
    return out


def master(tickets):
    """The master sub-step counter: everything added after start, summed over the given tickets."""
    return sum(growth(t)["total"] for t in tickets)


def fmt(minutes):
    """90 -> '1h 30m', 2000 -> '1d 9h'; for badges and the terminal."""
    if minutes < 60:
        return f"{minutes}m"
    h, m = divmod(minutes, 60)
    if h < 24:
        return f"{h}h {m:02d}m"
    d, h = divmod(h, 24)
    return f"{d}d {h}h"
