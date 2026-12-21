#!/usr/bin/env python3
"""test_wellness_letters.py - offline tests for wellness_letters.py (T1079 step 2, autopilot 2026-11-28).

Sends nothing, calls no model (coach.ask is replaced so the fixed fallback goals are used), and writes only into a
temp HOME: the live wellness-prefs.json and every real ~/documents/<person>/coach folder are never touched.
Run: python3 test_wellness_letters.py   (prints PASS/FAIL per check and a total)
"""
import datetime
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coach
import email_feedback
import wellness_letters as wl
import wellness_prefs

RESULTS = []


def check(name, ok):
    RESULTS.append(ok)
    print(("PASS " if ok else "FAIL ") + name)


def utc(s):
    return datetime.datetime.fromisoformat(s).replace(tzinfo=datetime.timezone.utc)


tmp = Path(tempfile.mkdtemp(prefix="wl-test-"))
wl.HOME = tmp
jason_dir = coach.DIR
coach.ask = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no model in tests"))
email_feedback.opted_out = lambda p: p == "optout"

# send_time
check("window start", wl.send_time({"freq": "daily", "when": "evening"}) == "17:00")
check("own time", wl.send_time({"freq": "daily", "when": "own", "own": "07:30"}) == "07:30")
check("never freq", wl.send_time({"freq": "never", "when": "morning"}) == "")
check("never when", wl.send_time({"freq": "daily", "when": "never"}) == "")
check("late is 06:00 not midnight", wl.send_time({"freq": "daily", "when": "late"}) == "06:00")

# due: 2026-12-04 is a Friday. 13:30 UTC = 08:30 New York.
fri_ny = {"freq": "friday", "when": "morning", "tz": "America/New_York"}
check("friday 08:30 NY due", wl.due(fri_ny, utc("2026-12-04T13:30"))[0])
check("friday 07:30 NY not yet", not wl.due(fri_ny, utc("2026-12-04T12:30"))[0])
check("friday 10:30 NY too late (2h window)", not wl.due(fri_ny, utc("2026-12-04T15:30"))[0])
check("thursday not due", not wl.due(fri_ny, utc("2026-12-03T13:30"))[0])
mwf = {"freq": "mwf", "when": "morning", "tz": "America/New_York"}
check("mwf wednesday due", wl.due(mwf, utc("2026-12-02T13:30"))[0])
check("mwf tuesday not", not wl.due(mwf, utc("2026-12-01T13:30"))[0])
la = {"freq": "daily", "when": "morning", "tz": "America/Los_Angeles"}
check("LA uses its own clock (08:30 NY = 05:30 LA, not due)", not wl.due(la, utc("2026-12-04T13:30"))[0])
check("LA 08:30 local due", wl.due(la, utc("2026-12-04T16:30"))[0])
check("local date follows tz", wl.due({"freq": "daily", "when": "night", "tz": "Asia/Seoul"},
                                       utc("2026-12-04T16:00"))[1] == datetime.date(2026, 12, 5))

# recipients
prefs = {"jason": dict(fri_ny), "mom": dict(fri_ny), "robin": dict(fri_ny), "optout": dict(fri_ny),
         "casey": {"freq": "never", "when": "morning", "tz": "America/New_York"}}
wellness_prefs.load = lambda: prefs
rows = {p: why for p, _, why in wl.recipients(utc("2026-12-04T13:30"))}
check("jason skipped (keeps heal_reminders)", rows["jason"] == "jason keeps heal_reminders")
check("mom due", rows["mom"] == "")
check("robin paused", rows["robin"].startswith("paused until"))
check("opted out skipped", rows["optout"] == "opted out")
check("never skipped", rows["casey"] == "not due now")

# letter: own folder, general role, nothing of Jason's
subject, plain, page = wl.letter("mom", datetime.date(2026, 12, 4))
check("goals written in mom's own folder", (tmp / "documents/mom/coach/day-2026-12-04.json").exists())
check("coach.DIR restored to Jason's", coach.DIR == jason_dir)
check("coach.ROLE restored (Jason's mentions his story)", "relationship ended" in coach.ROLE)
check("no Jason/Robin story in the letter", all(w not in plain for w in ("Robin", "relationship", "pause")))
check("988 footer", "988" in plain and "988" in page)
check("prefs link is mom's own token", email_feedback.tokens()["mom"] in plain and email_feedback.tokens()["jason"] not in plain)
check("fallback goals used", any(g in plain for g in coach.FALLBACK_GOALS))
check("html lang", '<html lang="en">' in page)

# stamp: once a day
(tmp / "documents/mom/coach/.last-letter").write_text("2026-12-04")
rows = {p: why for p, _, why in wl.recipients(utc("2026-12-04T13:30"))}
check("stamped today = not again", rows["mom"] == "already sent today")

print(f"{sum(RESULTS)}/{len(RESULTS)} PASS")
sys.exit(0 if all(RESULTS) else 1)
