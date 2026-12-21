#!/usr/bin/env python3
"""wellness_summary.py - the weekly wellness RESULTS SUMMARY to Jason (T1079 step 4, autopilot 2026-11-29).

Jason 2026-11-28 (T1079): "results sent to Jason". Answer on the item (2026-11-28, recommended default): SUMMARY
ONLY -- whether each person signed up, how many small goals they finished, and the mood trend. The wellness page
(wellness_prefs.py) tells each person exactly this before they save: "What Jason sees: only a summary (whether you
signed up, how many small goals you finished, and the mood trend). Anything you write stays yours."

WHAT THIS READS, AND WHAT IT NEVER READS
  Reads: wellness-prefs.json (freq / when / tz only), family-emails.json (paused_until), email_feedback.opted_out,
  and from each person's OWN coach folder ~/documents/<person>/coach/day-*.json ONLY two kinds of numbers:
  pm.results values (done / part / no) and am.mood / pm.mood (1-5).
  Never reads or copies: goal wording, "in the way", "blocked", "easier", diary text, profile.json (the coach's
  notes about them), or anyone's email address. `_numbers()` is the one place day files are opened, and it keeps
  only those numbers, so a later edit cannot leak words into the letter by accident.
  Jason is not in his own summary (his own loop is heal_reminders + coach under ~/documents/jason).

KNOWN GAP (2026-11-29): only Jason has a way to answer goals and mood (journal_email.py is wired to his token only,
email_feedback.py line 77). Until the family letters get answer links, "goals" and "mood" read "no answers yet" for
everyone else. That is correct output, not a bug; the gap is noted on T1079.

NOT LIVE YET: no cron line. Step 6 of T1079 turns it on. Default send: Sunday 19:00 America/New_York, once a week
(the 7 days before it), so it lands after the Friday letter week (recommended default, autopilot).
Usage:
  wellness_summary.py --dry [--at YYYY-MM-DD]   print the plain-text summary, send nothing
  wellness_summary.py --scheduled               send to Jason (family-emails.json jason.to); needs the cron line
Functions: summarize, trend, letter, main. Variables: DAYS_BACK, MOOD_STEP.
"""
import datetime
import html
import json
import sys
from email.message import EmailMessage
from pathlib import Path

HOME = Path.home()
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

DAYS_BACK = 7
MOOD_STEP = 0.5     # a week-to-week change in average mood smaller than this reads "steady"
FREQ_WORDS = {"daily": "every day", "mwf": "Mon, Wed and Fri", "friday": "Fridays", "never": "never"}
WHEN_WORDS = {"morning": "morning", "afternoon": "afternoon", "evening": "evening", "night": "night",
              "late": "early morning", "own": "their own time", "never": "never"}


def _numbers(person: str, day: datetime.date) -> dict:
    """{'results': [done|part|no...], 'moods': [1-5...]} from one day file. Words are dropped here on purpose."""
    f = HOME / "documents" / person / "coach" / f"day-{day.isoformat()}.json"
    try:
        d = json.loads(f.read_text())
    except (OSError, ValueError):
        return {"results": [], "moods": []}
    res = [v for v in ((d.get("pm") or {}).get("results") or {}).values() if v in ("done", "part", "no")]
    moods = [m for m in ((d.get("am") or {}).get("mood"), (d.get("pm") or {}).get("mood"))
             if isinstance(m, int) and not isinstance(m, bool) and 1 <= m <= 5]
    return {"results": res, "moods": moods}


def trend(this_week: list, last_week: list) -> str:
    """'up' / 'down' / 'steady' / 'no answers yet' / 'first week (avg X)'. Inputs are 1-5 mood numbers."""
    if not this_week:
        return "no answers yet"
    now = sum(this_week) / len(this_week)
    if not last_week:
        return f"first week (avg {now:.1f} of 5)"
    diff = now - sum(last_week) / len(last_week)
    word = "up" if diff >= MOOD_STEP else "down" if diff <= -MOOD_STEP else "steady"
    return f"{word} (avg {now:.1f} of 5)"


def summarize(end: datetime.date) -> list:
    """One row per person in wellness-prefs.json (Jason left out), for the DAYS_BACK days ending the day before `end`.

    Row: {person, status, goals, mood}. status = signed-up words, 'opted out', 'paused until ...' or 'chose never'.
    """
    import email_feedback
    import wellness_prefs
    fam = json.loads((HERE / "family-emails.json").read_text())
    rows = []
    for person, pref in sorted(wellness_prefs.load().items()):
        if person == "jason":
            continue
        paused = (fam.get(person) or {}).get("paused_until", "")
        if email_feedback.opted_out(person):
            status = "opted out of emails"
        elif paused and paused > end.isoformat():
            status = f"paused until {paused}"
        elif pref.get("freq") == "never" or pref.get("when") == "never":
            status = "chose no wellness emails"
        else:
            status = (f"signed up: {FREQ_WORDS.get(pref.get('freq'), '?')}, "
                      f"{WHEN_WORDS.get(pref.get('when'), '?')}")
        week = [_numbers(person, end - datetime.timedelta(days=i)) for i in range(1, DAYS_BACK + 1)]
        before = [_numbers(person, end - datetime.timedelta(days=i)) for i in range(DAYS_BACK + 1, 2 * DAYS_BACK + 1)]
        res = [r for d in week for r in d["results"]]
        goals = (f"{res.count('done')} done, {res.count('part')} partly, {res.count('no')} not, of {len(res)}"
                 if res else "no answers yet")
        mood = trend([m for d in week for m in d["moods"]], [m for d in before for m in d["moods"]])
        rows.append({"person": person, "status": status, "goals": goals, "mood": mood})
    return rows


def letter(end: datetime.date) -> tuple:
    """(subject, plain, html) for Jason. Only the summarize() rows go in; no words of theirs."""
    rows = summarize(end)
    start = end - datetime.timedelta(days=DAYS_BACK)
    span = f"{start:%b %d} to {end - datetime.timedelta(days=1):%b %d}"
    subject = f"Wellness summary, {span}"
    head = "Summary only, as each person was told. What they write stays theirs."
    if not rows:
        body = "Nobody has chosen wellness emails yet."
        plain = f"{subject}\n\n{head}\n\n{body}\n"
    else:
        plain = f"{subject}\n\n{head}\n\n" + "\n\n".join(
            f"{r['person'].title()}\n  {r['status']}\n  Small goals: {r['goals']}\n  Mood: {r['mood']}" for r in rows) + "\n"
    e = html.escape
    cell = 'style="padding:6px 10px 6px 0;font:15px system-ui;color:#2B2442;vertical-align:top"'
    table = ("<p style=\"font:15px system-ui;color:#2B2442\">Nobody has chosen wellness emails yet.</p>" if not rows else
             '<table role="presentation" cellpadding="0" cellspacing="0"><tr>'
             + "".join(f'<th {cell} align="left">{h}</th>' for h in ("Who", "Choice", "Small goals", "Mood")) + "</tr>"
             + "".join("<tr>" + "".join(f"<td {cell}>{e(r[k] if k != 'person' else r[k].title())}</td>"
                                        for k in ("person", "status", "goals", "mood")) + "</tr>" for r in rows)
             + "</table>")
    page = (f'<!doctype html><html lang="en"><body style="margin:0;background:#FBFAFD;padding:24px 16px">'
            f'<div style="max-width:600px;margin:0 auto"><h1 style="font:400 24px Georgia,serif;color:#2B2442">{e(subject)}</h1>'
            f'<p style="font:14px system-ui;color:#6B6383">{e(head)}</p>{table}</div></body></html>')
    return subject, plain, page


def main() -> None:
    """--dry prints, --scheduled sends to Jason; anything else prints usage."""
    args = sys.argv[1:]
    end = datetime.date.today()
    if "--at" in args:
        end = datetime.date.fromisoformat(args[args.index("--at") + 1])
    if "--dry" in args:
        print(letter(end)[1])
        return
    if "--scheduled" not in args:
        print(__doc__.split("Usage:")[1].split("Functions:")[0].strip())
        return
    import weekly_email
    fam = json.loads((HERE / "family-emails.json").read_text())
    to = (fam.get("jason") or {}).get("to")
    subject, plain, page = letter(end)
    msg = EmailMessage()
    msg["Subject"], msg["From"] = subject, f"Hermes <{weekly_email.GMAIL}>"
    msg["To"] = to if isinstance(to, str) else ", ".join(to or [])
    msg.set_content(plain)
    msg.add_alternative(page, subtype="html")
    weekly_email.smtp_send(msg)
    print(f"{end} sent wellness summary to jason", flush=True)     # never the address


if __name__ == "__main__":
    main()
