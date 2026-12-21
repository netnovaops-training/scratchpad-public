#!/usr/bin/env python3
"""wellness_prefs.py - "Choose your wellness emails" page for the Friday email (T1079 step 1, autopilot 2026-11-28).

Jason 2026-11-28: next Friday's email asks each person how often they want wellness emails (Daily / Mon-Wed-Fri /
Friday / Never) and when (8 AM-noon, noon-5 PM, 5-8 PM, 8 PM-midnight, midnight-8 AM, their own time, or never),
in their own time zone. This module is the page behind that button: /email/<token>/wellness.

Route: email_feedback.handle() matches the person's token and hands `wellness` here (same door as the thumbs links:
Caddy /email/* -> notes_api -> email_feedback). There is no sign-in on these links, so the token is the credential.
MAIL SCANNERS OPEN LINKS: GET only shows the form with the saved choice; only the form's POST saves.

Saved: wellness-prefs.json next to this file, {person: {freq, when, own, tz, at}}, mode 600, written to a temp file
and renamed under a lock, so two saves at once never leave half a file. Only fixed choices are stored (anything else
in the POST is ignored); no diary words, no email address. Nothing is emailed to Jason here: the results summary is
step 4 (summary only, said plainly on the page, Answer on T1079 2026-11-28).

Functions: load, save, choice_for, handle (called by email_feedback), page_html.
Variables: PREFS, FREQ, WHEN, ZONES, MAX_BODY.
"""
import datetime
import fcntl
import html
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
PREFS = HERE / "wellness-prefs.json"
FAMILY = HERE / "family-emails.json"     # read only for each person's tz default (never printed: it holds addresses)
MAX_BODY = 2_000                          # the form is a few short fields; anything bigger is not this form

FREQ = {"daily": "Every day", "mwf": "Monday, Wednesday and Friday", "friday": "Friday only", "never": "Never"}
WHEN = {"morning": "8 AM to noon", "afternoon": "Noon to 5 PM", "evening": "5 PM to 8 PM",
        "night": "8 PM to midnight", "late": "Midnight to 8 AM", "own": "At my own time", "never": "Never"}
ZONES = {"America/New_York": "Eastern (New York)", "America/Chicago": "Central (Chicago)",
         "America/Denver": "Mountain (Denver)", "America/Phoenix": "Arizona (Phoenix)",
         "America/Los_Angeles": "Pacific (Los Angeles)", "America/Anchorage": "Alaska",
         "Pacific/Honolulu": "Hawaii", "Asia/Seoul": "Korea (Seoul)", "Europe/London": "UK (London)", "UTC": "UTC"}
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_INK, _ACCENT = "#2B2442", "#6A4FB0"     # the same ink + button purple as email_feedback._page


def load() -> dict:
    """All saved choices ({} when none yet or the file is unreadable: the page then shows the defaults)."""
    try:
        return json.loads(PREFS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(person: str, choice: dict) -> None:
    """Store one person's choice: lock, read, replace that one entry, write temp + rename (mode 600)."""
    with open(str(PREFS) + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        data = load()
        data[person] = choice
        fd, tmp = tempfile.mkstemp(dir=str(HERE), prefix=".wellness-", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1, sort_keys=True)
        os.chmod(tmp, 0o600)
        os.replace(tmp, PREFS)


def _default_tz(person: str) -> str:
    try:
        tz = json.loads(FAMILY.read_text(encoding="utf-8")).get(person, {}).get("tz")
    except (OSError, ValueError, AttributeError):
        tz = None
    return tz if tz in ZONES else "America/New_York"


def choice_for(person: str) -> dict:
    """The saved choice, or the defaults (Friday only, 8 AM to noon, own tz) when nothing is saved yet."""
    c = load().get(person) or {}
    return {"freq": c.get("freq", "friday"), "when": c.get("when", "morning"), "own": c.get("own", ""),
            "tz": c.get("tz") or _default_tz(person), "saved": bool(c)}


def _radios(name: str, options: dict, picked: str) -> str:
    return "".join(
        f"<label class=r><input type=radio name={name} value={k}{' checked' if k == picked else ''}> "
        f"{html.escape(v)}</label>" for k, v in options.items())


def page_html(title: str, body: str) -> bytes:
    """The page shell: phone first, the page's purple on the native radios (accent-color), visible focus."""
    css = (f"body{{font:17px/1.5 system-ui;max-width:460px;margin:6vh auto;padding:0 20px;color:{_INK};"
           f"accent-color:{_ACCENT};touch-action:manipulation}}"
           "h1{font:400 30px Georgia,serif;margin:0 0 8px}"
           "fieldset{border:1px solid #D9D3E6;border-radius:12px;margin:18px 0;padding:6px 14px 10px}"
           "legend{font-weight:600;padding:0 6px}"
           ".r{display:flex;align-items:center;gap:10px;min-height:44px}"
           ".r input{width:22px;height:22px;margin:0}"
           "select,input[type=time]{font:inherit;padding:8px 10px;border-radius:8px;border:1px solid #B9AFCF;"
           "min-height:44px}"
           f"button{{font:600 17px system-ui;padding:14px 24px;border-radius:12px;border:0;background:{_ACCENT};"
           "color:#fff;min-height:48px}button:hover{background:#563C99}"
           f"button:focus-visible,select:focus-visible,input:focus-visible{{outline:3px solid {_ACCENT};"
           "outline-offset:2px}.note{color:#5C5470;font-size:15px}")
    return (f"<!doctype html><html lang=en><meta charset=utf-8>"
            f"<meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)}</title><style>{css}</style><body>{body}</body></html>").encode()


def _form(c: dict, error: str = "") -> bytes:
    tz_opts = "".join(f"<option value='{k}'{' selected' if k == c['tz'] else ''}>{html.escape(v)}</option>"
                      for k, v in ZONES.items())
    err = f"<p role=alert style='color:#9B1C31'><strong>{html.escape(error)}</strong></p>" if error else ""
    now = "<p class=note>Your choice is saved. Change it any time here.</p>" if c["saved"] else ""
    return page_html("Your wellness emails", (
        "<h1>Your wellness emails</h1>"
        "<p>Short notes with a small goal and a kind quote. You choose how often and when.</p>"
        f"{now}{err}<form method=post>"
        f"<fieldset><legend>How often?</legend>{_radios('freq', FREQ, c['freq'])}</fieldset>"
        f"<fieldset><legend>What time of day?</legend>{_radios('when', WHEN, c['when'])}"
        f"<label class=r>My own time: <input type=time name=own value='{html.escape(c['own'])}' step=900 "
        "autocomplete=off></label></fieldset>"
        f"<fieldset><legend>Your time zone</legend><label class=r>Time zone "
        f"<select name=tz autocomplete=off>{tz_opts}</select></label></fieldset>"
        "<p class=note>What Jason sees: only a summary (whether you signed up, how many small goals you finished, "
        "and the mood trend). Anything you write stays yours.</p>"
        "<button>Save my choices</button></form>"))


def _one(f: dict, k: str) -> str:
    return (f.get(k) or [""])[0].strip()[:40]


def handle(req, method: str, send, person: str) -> None:
    """GET: the form with the saved choice (records nothing). POST: validate and save; 400 back to the form."""
    if method == "GET":
        return send(req, 200, _form(choice_for(person)))
    try:
        n = int(req.headers.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if n <= 0 or n > MAX_BODY:
        return send(req, 413, page_html("Too long", "<p>That did not look like the form. Open the link again.</p>"))
    f = parse_qs(req.rfile.read(n).decode("utf-8", "replace"))
    freq, when, own, tz = _one(f, "freq"), _one(f, "when"), _one(f, "own"), _one(f, "tz")
    c = {"freq": freq, "when": when, "own": own, "tz": tz, "saved": False}
    if freq not in FREQ or when not in WHEN or tz not in ZONES:
        c.update({k: v for k, v in choice_for(person).items() if k in ("freq", "when", "tz") and c[k] not in
                  {"freq": FREQ, "when": WHEN, "tz": ZONES}[k]})
        return send(req, 400, _form(c, "Please pick one answer in each group, then save."))
    if when == "own" and not _HHMM.match(own):
        return send(req, 400, _form(c, "Please type your own time (for example 07:30), or pick a time of day."))
    save(person, {"freq": freq, "when": when, "own": own if when == "own" else "", "tz": tz,
                  "at": datetime.datetime.now().isoformat(timespec="seconds")})
    said = "No wellness emails." if freq == "never" or when == "never" else (
        f"{FREQ[freq]}, {('at ' + own) if when == 'own' else WHEN[when].lower()}, {ZONES[tz]} time.")
    return send(req, 200, page_html("Saved", f"<h1>Saved</h1><p>{html.escape(said)}</p>"
                                    "<p class=note>You can change this any time from the same link.</p>"))
