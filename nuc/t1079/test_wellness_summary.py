#!/usr/bin/env python3
"""test_wellness_summary.py - offline tests for wellness_summary.py (T1079 step 4, autopilot 2026-11-29).

Sends nothing. Uses a temp HOME and a fake prefs loader, so the live wellness-prefs.json and every real
~/documents/<person>/coach folder are never read or written. Main check: words written by a person (goal text,
"in the way", "blocked", "easier") never reach the summary, only numbers do.
Run: python3 test_wellness_summary.py   (PASS/FAIL per check and a total)
"""
import datetime
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import email_feedback
import wellness_prefs
import wellness_summary as ws

RESULTS = []


def check(name, ok):
    RESULTS.append(ok)
    print(("PASS " if ok else "FAIL ") + name)


tmp = Path(tempfile.mkdtemp(prefix="ws-test-"))
ws.HOME = tmp
email_feedback.opted_out = lambda p: p == "optout"
PREFS = {"jason": {"freq": "daily", "when": "morning"}, "mom": {"freq": "friday", "when": "afternoon"},
         "casey": {"freq": "daily", "when": "never"}, "optout": {"freq": "daily", "when": "morning"},
         "robin": {"freq": "daily", "when": "morning"}}
wellness_prefs.load = lambda: PREFS
END = datetime.date(2026, 12, 6)        # a Sunday; week = Nov 29 .. Dec 5


def day(person, d, **kw):
    f = tmp / "documents" / person / "coach" / f"day-{d.isoformat()}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(kw))


SECRET = "SECRETWORDS"
day("mom", END - datetime.timedelta(days=1), suggested=[SECRET + " goal"], watch=SECRET,
    am={"mood": 4, "in_the_way": SECRET}, pm={"results": {SECRET + " goal": "done", "b": "part"}, "mood": 5,
                                              "blocked": SECRET, "easier": SECRET})
day("mom", END - datetime.timedelta(days=3), pm={"results": {"x": "no"}, "mood": True})   # bool is not a mood
day("mom", END - datetime.timedelta(days=9), am={"mood": 2})                              # last week
day("mom", END - datetime.timedelta(days=20), am={"mood": 1})                             # too old, ignored
(tmp / "documents" / "casey" / "coach").mkdir(parents=True)
(tmp / "documents" / "casey" / "coach" / f"day-{(END - datetime.timedelta(days=2)).isoformat()}.json").write_text("{bad")

# trend
check("trend none", ws.trend([], [3]) == "no answers yet")
check("trend first", ws.trend([4], []).startswith("first week"))
check("trend up", ws.trend([4, 5], [2]).startswith("up"))
check("trend down", ws.trend([2], [4]).startswith("down"))
check("trend steady", ws.trend([3, 3.2], [3]).startswith("steady"))

rows = {r["person"]: r for r in ws.summarize(END)}
check("jason left out", "jason" not in rows)
check("mom signed up", rows["mom"]["status"] == "signed up: Fridays, afternoon")
check("mom goals counted", rows["mom"]["goals"] == "1 done, 1 partly, 1 not, of 3")
check("mom mood up from 2 to 4.5", rows["mom"]["mood"].startswith("up (avg 4.5"))
check("casey chose never", rows["casey"]["status"] == "chose no wellness emails")
check("casey bad file = no answers", rows["casey"]["goals"] == "no answers yet" and rows["casey"]["mood"] == "no answers yet")
check("opted out", rows["optout"]["status"] == "opted out of emails")
fam = json.loads((Path(ws.HERE) / "family-emails.json").read_text())
jp = fam.get("robin", {}).get("paused_until", "")
check("robin paused (live family-emails.json)", rows["robin"]["status"].startswith("paused") == bool(jp and jp > END.isoformat()))

subject, plain, page = ws.letter(END)
check("subject span", subject == "Wellness summary, Nov 29 to Dec 05")
check("no words in plain", SECRET not in plain)
check("no words in html", SECRET not in page)
check("no @ in letter", "@" not in plain and "@" not in page)
check("says summary only", "Summary only" in plain)

wellness_prefs.load = dict
check("nobody yet", "Nobody has chosen" in ws.letter(END)[1])

print(f"{sum(RESULTS)}/{len(RESULTS)} {'ALL PASS' if all(RESULTS) else 'FAILURES'}")
sys.exit(0 if all(RESULTS) else 1)
