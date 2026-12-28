"""Build each person's appointment calendar (.ics) from the mail-library notes (12-21, ticket
P1-OPS-print-dammit-calendar-feed-va-voc).

Jason decided 12-21: full details in each event; VA health, Voc Rehab / VR&E, Jason's own and any other appointment
found in either mailbox; titles carry the name (Mom / Jason). The .ics files go to pat /data/cal/<who>.ics, served at
the secret link /cal/<token>.ics (cal.py on pat), which her Google Calendar and Jason's Proton Calendar subscribe to.

How it works:
  1. Notes whose text mentions an appointment word are sent to the home gateway (model "private", PC GPU) one at a
     time with a strict "copy, never invent" prompt that returns JSON: the appointments in that note.
  2. Answers are cached by note file name + size in cache/<who>.json, so a nightly re-run only asks about new notes.
  3. Reminders for the same date and time become one event; the newest note sets its status. Events without a time are
     only joined when they look alike. A "rescheduled" note has a new date, so the old date is a separate event: it is
     marked "MOVED?", never removed, because the model could be wrong and a missed visit is worse than one to check.
  4. Times are Las Vegas time (America/Los_Angeles), written as UTC. Two reminders: 1 day and 2 hours before.

Run (PC):  pass-cli run --env-file ..\\resume-maker\\rm.env -- python cal_build.py   (LLM_URL = NUC :8553)
Output:    out/mom.ics, out/jason.ics, out/<who>.json (the event list, for checking)
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

LIB = Path(r"D:\ai-stack\All-Documents\Markdown")
WHO = {"mom": ("Mom career library", "Mom"), "jason": ("Jason career library", "Jason")}
HERE = Path(__file__).parent
TZ = ZoneInfo("America/Los_Angeles")
WORDS = re.compile(r"appointment|interview|orientation|meeting|scheduled|rescheduled|visit|hearing|exam|session"
                   r"|webinar|class|giveaway|event|upcoming|booked|reminder|check-in|intake|mediation", re.I)   # 12-24 more booking words
LLM_URL = os.environ.get("LLM_URL", "http://100.64.0.10:8553/v1/chat/completions")

PROMPT = """You read one saved email note and list the appointments in it. Copy facts exactly; never invent.
An appointment = a meeting, visit, interview, class, orientation, hearing, exam or event that has a real date.
Skip: surveys, newsletters, ads, payment due dates, policy notices, things with no date.
Today is {today}. The note was received {got}.
Return JSON only: {{"appts": [{{
  "title": "short plain title, e.g. 'VA Women's Health' or 'Voc Rehab - Felicia Dorsey (video)'",
  "date": "YYYY-MM-DD", "start": "HH:MM 24h or empty if no time", "end": "HH:MM or empty",
  "status": "confirmed | rescheduled | cancelled",
  "place": "address / room / building, or video link, or empty",
  "phone": "phone number or empty",
  "with": "person or clinic/office, or empty",
  "details": "the to-do list and other useful facts, short lines"
}}]}}
If there is none, return {{"appts": []}}.

NOTE:
{note}"""


def llm(note, got):
    body = {"model": "private", "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": PROMPT.format(today=dt.date.today(), got=got, note=note[:6000])}]}
    req = urllib.request.Request(LLM_URL, json.dumps(body).encode(), {
        "Content-Type": "application/json", "Authorization": "Bearer " + os.environ["LLM_KEY"]})
    with urllib.request.urlopen(req, timeout=180) as r:
        txt = json.load(r)["choices"][0]["message"]["content"]
    txt = txt[txt.find("{"): txt.rfind("}") + 1]
    return json.loads(txt).get("appts", [])


def good(a):
    """Keep only appointments with a real date and a title (the model sometimes returns empty shells)."""
    try:
        dt.date.fromisoformat(a.get("date", ""))
    except ValueError:
        return False
    return bool((a.get("title") or "").strip())


def clock(t):
    """Return t when it is a real 24-hour time, else "" (an event without a time).

    A model answer such as "24:00" used to stop the whole build in utc(), and stayed in the cache for every later run.
    """
    return t if re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", t or "") else ""


PLAIN = set("""a an and at for from in my of on or the to with your appointment appointments appt visit meeting event
events session class classes reminder scheduled rescheduled video call phone online virtual free va mom jason""".split())


def alike(a, b):
    """True when two events look like the same visit: same phone, or a telling word shared in title or person."""
    def telling(x):
        return set(re.findall(r"[a-z0-9]{2,}", f"{x.get('title') or ''} {x.get('with') or ''}".lower())) - PLAIN
    digits = [re.sub(r"\D", "", x.get("phone") or "")[-10:] for x in (a, b)]
    return (len(digits[0]) == 10 and digits[0] == digits[1]) or bool(telling(a) & telling(b))


def collect(who):
    folder, _ = WHO[who]
    cpath = HERE / "cache" / f"{who}.json"
    cache = json.loads(cpath.read_text(encoding="utf-8")) if cpath.exists() else {}
    out = []
    for f in sorted((LIB / folder).glob("*.md")):
        txt = f.read_text(encoding="utf-8", errors="replace")
        if not WORDS.search(txt):
            continue
        key = f"{f.name}:{len(txt)}"
        if key not in cache:
            try:
                cache[key] = [a for a in llm(txt, f.name[:10]) if good(a)]
            except Exception as e:  # noqa: BLE001  one bad answer never stops the run; retried next time
                print(json.dumps({"skip": f.name, "why": type(e).__name__}), file=sys.stderr)
                continue
            cpath.parent.mkdir(exist_ok=True)
            cpath.write_text(json.dumps(cache, indent=1), encoding="utf-8")
        for a in cache[key]:
            out.append(dict(a, note=f.name, got=f.name[:10], start=clock(a.get("start")), end=clock(a.get("end"))))
    return out


def merge(appts):
    """One event per (date, start). VA sends 2-4 reminder mails per visit and the model titles them differently, so
    place/title can't be part of the key (12-21 first run: 41 events, about half doubles). Newest note sets the
    status; empty fields are filled from the older notes; the longest title/details win (most specific).
    Without a time the date alone is too little: until 12-22 a dentist visit and a food giveaway on one day became one
    event. Those are joined only when alike(); each extra one gets "nth", which keeps its uid apart from the first."""
    best = {}
    for a in sorted((dict(a) for a in appts), key=lambda a: a["got"]):
        k = (a["date"], a.get("start", ""), 0)
        if not k[1]:
            while k in best and not alike(best[k], a):
                k = (*k[:2], k[2] + 1)
        old = best.get(k)
        if old:
            for f in ("place", "phone", "with"):
                a[f] = a.get(f) or old.get(f, "")
            for f in ("title", "details"):
                if len(old.get(f) or "") > len(a.get(f) or ""):
                    a[f] = old[f]
        a["nth"] = k[2]
        best[k] = a
    events = sorted(best.values(), key=lambda a: (a["date"], a.get("start", ""), a["nth"]))
    return mark_moved(events, [a for a in appts if (a.get("status") or "").lower() == "rescheduled"])


def mark_moved(events, moves):
    """Warn on the old date of a moved visit; returns events.

    moves = the "rescheduled" notes. An old date is an alike event from an earlier note that was still ahead when the
    move came in. It is marked only when there is exactly one: with weekly visits nobody can tell which one moved.
    """
    for m in moves:
        old = [e for e in events if e["date"] != m["date"] and e["got"] < m["got"] <= e["date"]
               and (e.get("status") or "").lower() != "cancelled" and alike(e, m)]
        if len(old) == 1 and not old[0]["title"].startswith("MOVED?"):
            new = f"{dt.date.fromisoformat(m['date']):%b %d}" + (f" at {m['start']}" if m.get("start") else "")
            old[0]["title"] = f"MOVED? Check: maybe now {new}. {old[0]['title']}"
    return events


def uid_of(who, a):
    """Stable id of an event. The first event of a date and time keeps the id it had before "nth" existed (12-22), so
    the "Added" marks on the page still fit."""
    nth = f"|{a['nth']}" if a.get("nth") else ""
    return hashlib.sha256(f"{who}|{a['date']}|{a.get('start', '')}{nth}".encode()).hexdigest()[:16]


def esc(s):
    return str(s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    """RFC 5545: lines over 75 octets continue on the next line after a space."""
    b, out = line.encode(), []
    while len(b) > 74:
        cut = 74
        while (b[cut] & 0xC0) == 0x80:   # never split a UTF-8 character
            cut -= 1
        out.append(b[:cut].decode())
        b = b" " + b[cut:]
    out.append(b.decode())
    return "\r\n".join(out)


def utc(d, hm):
    h, m = map(int, hm.split(":"))
    return dt.datetime.combine(d, dt.time(h, m), TZ).astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ics(who, appts):
    name = WHO[who][1]
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Print Dammit//Appointments//EN", "CALSCALE:GREGORIAN",
         f"X-WR-CALNAME:{name}'s appointments", "X-WR-TIMEZONE:America/Los_Angeles",
         "REFRESH-INTERVAL;VALUE=DURATION:PT4H", "X-PUBLISHED-TTL:PT4H"]
    for a in appts:
        d = dt.date.fromisoformat(a["date"])
        uid = a.get("uid") or uid_of(who, a)
        st = (a.get("status") or "confirmed").lower()
        L += ["BEGIN:VEVENT", f"UID:{uid}@msdee.example.com", f"DTSTAMP:{now}"]
        if re.fullmatch(r"\d{1,2}:\d{2}", a.get("start") or ""):
            L.append(f"DTSTART:{utc(d, a['start'])}")
            end = a.get("end") if re.fullmatch(r"\d{1,2}:\d{2}", a.get("end") or "") else None
            if end and utc(d, end) > utc(d, a["start"]):
                L.append(f"DTEND:{utc(d, end)}")
            else:
                L.append("DURATION:PT1H")
        else:
            L += [f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{d + dt.timedelta(days=1):%Y%m%d}"]
        title = f"{name}: {a['title']}" + (" (CANCELLED)" if st == "cancelled" else "")
        desc = "\n".join(x for x in [
            f"With: {a['with']}" if a.get("with") else "", f"Phone: {a['phone']}" if a.get("phone") else "",
            f"Where: {a['place']}" if a.get("place") else "", a.get("details") or "",
            f"From the email note: {a['note']}"] if x)
        L += [fold(f"SUMMARY:{esc(title)}"), fold(f"DESCRIPTION:{esc(desc)}")]
        if a.get("place"):
            L.append(fold(f"LOCATION:{esc(a['place'])}"))
        L.append("STATUS:CANCELLED" if st == "cancelled" else "STATUS:CONFIRMED")
        if st != "cancelled":
            for trig, txt in (("-P1D", "tomorrow"), ("-PT2H", "in 2 hours")):
                L += ["BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:{trig}", fold(f"DESCRIPTION:{esc(title)} {txt}"), "END:VALARM"]
        L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    return "\r\n".join(L) + "\r\n"


def google(who, a):
    """'Add to Google' link: Google's own event form, pre-filled; the person taps Save (no API, no subscription)."""
    from urllib.parse import urlencode
    d = dt.date.fromisoformat(a["date"])
    if re.fullmatch(r"\d{1,2}:\d{2}", a.get("start") or ""):
        s = utc(d, a["start"])
        e = utc(d, a["end"]) if re.fullmatch(r"\d{1,2}:\d{2}", a.get("end") or "") and utc(d, a["end"]) > s else \
            (dt.datetime.strptime(s, "%Y%m%dT%H%M%SZ") + dt.timedelta(hours=1)).strftime("%Y%m%dT%H%M%SZ")
    else:
        s, e = f"{d:%Y%m%d}", f"{d + dt.timedelta(days=1):%Y%m%d}"
    desc = "\n".join(x for x in [f"With: {a['with']}" if a.get("with") else "", f"Phone: {a['phone']}" if a.get("phone") else "",
                                 a.get("details") or ""] if x)
    return "https://calendar.google.com/calendar/render?" + urlencode(
        {"action": "TEMPLATE", "text": f"{WHO[who][1]}: {a['title']}", "dates": f"{s}/{e}", "details": desc[:1500],
         "location": a.get("place") or "", "ctz": "America/Los_Angeles"})


def main():
    (HERE / "out").mkdir(exist_ok=True)
    for who in WHO:
        appts = merge(collect(who))
        for a in appts:   # 12-22 page buttons: one-event .ics (Proton imports singles) + Google pre-filled form
            a["uid"] = uid_of(who, a)
            a["ics"] = ics(who, [a])
            a["google"] = google(who, a)
        (HERE / "out" / f"{who}.json").write_text(json.dumps(appts, indent=1), encoding="utf-8")
        (HERE / "out" / f"{who}.ics").write_text(ics(who, appts), encoding="utf-8", newline="")
        print(json.dumps({"who": who, "events": len(appts),
                          "upcoming": sum(a["date"] >= str(dt.date.today()) for a in appts)}))


if __name__ == "__main__":
    main()
