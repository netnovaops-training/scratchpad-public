#!/usr/bin/env python3
"""wellness_letters.py - per-person wellness letters from each person's saved choice (T1079 step 2, autopilot 2026-11-28).

Jason 2026-11-28 (T1079): the Friday email lets each person pick how often (Daily / Mon-Wed-Fri / Friday / Never)
and when (a time window, their own time, or never) in their own time zone (wellness_prefs.py, /email/<token>/wellness).
This script turns those choices into letters: small goals (Hermes' coach loop), a kind saying, a "you're not alone"
line, the 988 footer and a "change your choices" link.

NOTHING IS SHARED BETWEEN PEOPLE
  Each person has their OWN coach folder: ~/documents/<person>/coach/ (day files, profile, history), never Jason's
  ~/documents/jason/coach/. coach.py is reused as it is (copy-test-swap: Jason's live loop is not edited); this
  script points coach.DIR and coach.ROLE at the person for the length of one letter (`_coach_for`). That is safe
  only because this runs as its own cron process; notes_api (which also imports coach) never imports this module.
  The coach ROLE here is a general one: coach.ROLE talks about "rebuilding after a relationship ended", which is
  Jason's story and must never reach anyone else.

WHO GETS A LETTER
  Everyone in wellness-prefs.json EXCEPT jason (his own heal_reminders.py letters stay as they are until he says
  otherwise, T1079 Next line), anyone who opted out of emails (email_feedback.opted_out), anyone paused
  (family-emails.json paused_until in the future, e.g. Robin), and anyone whose freq or when is "never".
  Address: family-emails.json <person>.to, else weekly_email.TO_ZEE for casey. Never printed.

WHEN
  Due when today (their tz) matches freq and their local time has reached the send time but is less than
  2 hours past it (a missed run does not send a stale letter at night). Send time: window start (morning 08:00,
  afternoon 12:00, evening 17:00, night 20:00, late 06:00, picked so a "midnight to 8 AM" person is not woken at
  00:00) or their own HH:MM. Once a day per person (stamp file in their coach folder).

NOT LIVE YET (2026-11-28): there is no cron line. Step 6 of T1079 turns it on (Jason's token first, then Friday).
Usage:
  wellness_letters.py --dry [--person P] [--at YYYY-MM-DDTHH:MM]   who is due + the plain text, sends nothing
  wellness_letters.py --scheduled                                    send what is due (needs the cron line)
Functions: due, send_time, letter, recipients, main. Variables: SEND_HOUR, DAYS, ROLE, WINDOW_HOURS.
"""
import contextlib
import datetime
import html
import json
import sys
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = Path.home()
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

SEND_HOUR = {"morning": "08:00", "afternoon": "12:00", "evening": "17:00", "night": "20:00", "late": "06:00"}
DAYS = {"daily": {0, 1, 2, 3, 4, 5, 6}, "mwf": {0, 2, 4}, "friday": {4}}      # Monday = 0
WINDOW_HOURS = 2
ROLE = ("You are Hermes, a supportive coach who combines a clinical psychologist's insight, a goal-setting "
        "coach's practicality and a social worker's warmth. You are not a therapist and never diagnose. "
        "You help one adult take small, steady steps for their own wellbeing and lean on the people around them. "
        "Write in plain words, speak to them as 'you'.")


def send_time(pref: dict) -> str:
    """'HH:MM' for this person's choice, or '' when they chose never."""
    if pref.get("freq") == "never" or pref.get("when") == "never":
        return ""
    return pref.get("own", "") if pref.get("when") == "own" else SEND_HOUR.get(pref.get("when", ""), "")


def due(pref: dict, now_utc: datetime.datetime) -> tuple[bool, datetime.date]:
    """(is a letter due now, their local date). now_utc must be timezone-aware."""
    hhmm = send_time(pref)
    try:
        local = now_utc.astimezone(ZoneInfo(pref.get("tz") or "America/New_York"))
    except Exception:  # noqa: BLE001 -- a bad tz name is never stored by wellness_prefs, but never crash the run
        local = now_utc.astimezone(ZoneInfo("America/New_York"))
    if not hhmm or local.weekday() not in DAYS.get(pref.get("freq", ""), set()):
        return False, local.date()
    h, m = (int(x) for x in hhmm.split(":"))
    start = local.replace(hour=h, minute=m, second=0, microsecond=0)
    return start <= local < start + datetime.timedelta(hours=WINDOW_HOURS), local.date()


@contextlib.contextmanager
def _coach_for(person: str):
    """Point coach.py at this person's own folder and the general ROLE, then put Jason's back."""
    import coach
    old = coach.DIR, coach.ROLE
    coach.DIR, coach.ROLE = HOME / "documents" / person / "coach", ROLE
    try:
        yield coach
    finally:
        coach.DIR, coach.ROLE = old


def letter(person: str, day: datetime.date) -> tuple[str, str, str]:
    """(subject, plain, html) for one person. Uses only their coach folder and the shared saying banks."""
    import email_feedback
    import heal_reminders as hr
    i = (day - hr.START).days + 1000          # its own rotation, so it never mirrors Jason's letter of the day
    with _coach_for(person) as coach:
        plan = coach.morning_plan(day.isoformat())
    goals, watch = plan.get("suggested", []), plan.get("watch", "")
    q, who, ctx = hr.saying_for(i)
    alone = hr.ALONE[i % len(hr.ALONE)]
    prefs = f"{email_feedback.BASE}{email_feedback.tokens()[person]}/wellness"
    subject = "A small note for today"
    plain = (f"{subject}\n\n{alone}\n\nToday's small goals:\n" + "\n".join(f"- {g}" for g in goals)
             + (f"\nWatch for: {watch}" if watch else "") + f"\n\n\"{q}\"\n— {who}\n"
             + (f"{ctx}\n" if ctx else "") + f"\nChange how often or when: {prefs}\n\n{hr.FOOTER}\n\nHermes\n")
    e = html.escape
    p = lambda t, x="": f'<p style="margin:8px 0 0;font:17px/1.55 Georgia,serif;color:#2B2442{x}">{e(t)}</p>'
    small = lambda t: f'<p style="margin:4px 0 0;font:14px system-ui;color:#6B6383">{e(t)}</p>'
    sec = lambda label, inner: (f'<tr><td style="padding:18px 0 0"><div style="font:600 11px system-ui;letter-spacing:.14em;'
                                f'text-transform:uppercase;color:#8C839F">{label}</div>{inner}</td></tr>')
    rows = (sec("You're not alone", p(alone))
            + sec("Today's small goals", "".join(p("• " + g) for g in goals) + (small("Watch for: " + watch) if watch else ""))
            + sec("A saying", p(f"“{q}”", ";font-style:italic") + small(f"— {who}") + (small(ctx) if ctx else ""))
            + f'<tr><td style="padding:18px 0 0"><a href="{e(prefs)}" style="color:#4B3C86;font:15px system-ui">'
              f'Change how often or when</a></td></tr>'
            + f'<tr><td style="padding:22px 0 0;font:13px system-ui;color:#8C839F">{e(hr.FOOTER)}</td></tr>')
    page = (f'<!doctype html><html lang="en"><body style="margin:0;background:#FBFAFD"><table role="presentation" width="100%" '
            f'cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:28px 16px"><table role="presentation" '
            f'width="100%" style="max-width:560px" cellpadding="0" cellspacing="0"><tr><td style="font:400 28px Georgia,serif;'
            f'color:#2B2442">{e(subject)}</td></tr>{rows}<tr><td style="padding:18px 0 0;font:15px Georgia,serif;'
            f'color:#2B2442">Hermes</td></tr></table></td></tr></table></body></html>')
    return subject, plain, page


def _address(person: str, fam: dict) -> str:
    to = (fam.get(person) or {}).get("to")
    if not to and person == "casey":
        import weekly_email
        to = weekly_email.TO_ZEE
    return to if isinstance(to, str) else ", ".join(to or [])


def recipients(now_utc: datetime.datetime, only: str = "") -> list:
    """[(person, local_date, reason)]: reason '' = due, else why not. Jason is always skipped here."""
    import email_feedback
    import wellness_prefs
    fam = json.loads((HERE / "family-emails.json").read_text())
    out = []
    for person, pref in sorted(wellness_prefs.load().items()):
        if only and person != only:
            continue
        ok, day = due(pref, now_utc)
        paused = (fam.get(person) or {}).get("paused_until", "")
        why = ("jason keeps heal_reminders" if person == "jason" else "opted out" if email_feedback.opted_out(person)
               else f"paused until {paused}" if paused and paused > day.isoformat()
               else "no address" if not _address(person, fam) else "" if ok else "not due now")
        stamp = HOME / "documents" / person / "coach" / ".last-letter"
        if not why and stamp.exists() and stamp.read_text().strip() == day.isoformat():
            why = "already sent today"
        out.append((person, day, why))
    return out


def main() -> None:
    args = sys.argv[1:]
    now = datetime.datetime.now(datetime.timezone.utc)
    if "--at" in args:      # test a moment: naive time is read as UTC
        now = datetime.datetime.fromisoformat(args[args.index("--at") + 1]).replace(tzinfo=datetime.timezone.utc)
    only = args[args.index("--person") + 1] if "--person" in args else ""
    rows = recipients(now, only)
    if "--dry" in args:
        for person, day, why in rows:
            print(person, day, why or "DUE")
            if not why:
                print("  ", letter(person, day)[1].replace("\n", " ")[:900])
        return
    if "--scheduled" not in args:
        print(__doc__.split("Usage:")[1].split("Functions:")[0].strip())
        return
    import weekly_email
    fam = json.loads((HERE / "family-emails.json").read_text())
    for person, day, why in rows:
        if why:
            continue
        subject, plain, page = letter(person, day)
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, f"Hermes <{weekly_email.GMAIL}>", _address(person, fam)
        msg.set_content(plain)
        msg.add_alternative(page, subtype="html")
        weekly_email.smtp_send(msg)
        stamp = HOME / "documents" / person / "coach" / ".last-letter"
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(day.isoformat())
        print(f"{day} sent wellness letter to {person}", flush=True)      # the name only, never the address


if __name__ == "__main__":
    main()
