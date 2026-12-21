#!/usr/bin/env python3
"""journal_email.py - the daily emails' answers, saved straight into Jason's /notes (2026-11-28).

Jason (2026-11-28): answer the email with a radio (mood) and a diary, and a submit button that pushes ONLY that
into his notes (no pictures, no prompts copied in). Later the same day: morning and night. Morning = pick today's
small goals (Hermes suggests them, coach.py) and say what might get in the way; night = done / partly / not for
each goal, what got in the way, what was easier than expected. Those answers also go to coach.py's day file so
Hermes learns from them.

Gmail does not run forms inside an email, so the emails carry links; each opens
/email/<jason's token>/journal?s=<am|pm>&m=<1-5>&d=<YYYY-MM-DD>: a small page with the form, Save at the bottom.
(No s = the plain mood + diary page of the first version.)

MAIL SCANNERS OPEN LINKS BY THEMSELVES (see email_feedback.py), so GET only shows the page; only the page's POST
writes anything. Only Jason's token is accepted. One note per day, titled "Diary · <date>"; each save is added
under the last with its time. Limits: 20 KB request body, 8000 characters per text box, date within 3 days.
Wired in by email_feedback.handle() (action "journal"); reached through Caddy's /email/* route like the thumbs.
"""
import datetime
import html
import json
import re
import secrets
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coach  # noqa: E402

OPEN = Path.home() / "documents" / "jason" / "inbox" / "open"
MOODS = {1: "Rough", 2: "Low", 3: "Okay", 4: "Good", 5: "Great"}
RESULTS = {"done": "Done", "part": "Partly", "no": "Not today"}
MAX_BODY = 20_000
MAX_TEXT = 8_000
NOTES_URL = "https://example.org/jason/notes"
INK, SOFT, LINE, BTN = "#2B2442", "#5B5275", "#DCD6EA", "#6A4FB0"


def _today() -> datetime.date:
    from zoneinfo import ZoneInfo
    return datetime.datetime.now(ZoneInfo("America/New_York")).date()


def _day(raw: str) -> str:
    """The date in the link if it is a real date within 3 days of today, else today."""
    t = _today()
    try:
        d = datetime.date.fromisoformat(raw) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw or "") else t
    except ValueError:
        d = t
    return (d if abs((d - t).days) <= 3 else t).isoformat()


def _mood(raw: str) -> int:
    return int(raw) if raw in ("1", "2", "3", "4", "5") else 0


def page(title: str, body: str) -> bytes:
    return (f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)}</title><body style='font:17px/1.5 system-ui;max-width:540px;margin:6vh auto;"
            f"padding:0 20px;color:{INK};background:#FBFAFD'>{body}</body>").encode()


def _box(label: str, name: str, rows: int = 4) -> str:
    return (f"<label for={name} style='color:{SOFT}'>{label}</label><textarea id={name} name={name} rows={rows} "
            f"maxlength={MAX_TEXT} style='font:17px/1.5 system-ui;padding:12px;border:1px solid {LINE};border-radius:12px'></textarea>")


def _choice(kind: str, name: str, value: str, label: str, checked: bool) -> str:
    return (f"<label style='display:flex;align-items:center;gap:10px;min-height:44px;padding:0 14px;border:1px solid {LINE};"
            f"border-radius:12px;background:#fff'><input type={kind} name={name} value='{html.escape(value, quote=True)}'"
            f"{' checked' if checked else ''} style='width:20px;height:20px;flex:0 0 auto'> {html.escape(label)}</label>")


def _group(legend: str, inner: str) -> str:
    return (f"<fieldset style='border:0;padding:0;margin:0;display:flex;flex-direction:column;gap:8px'>"
            f"<legend style='margin-bottom:8px;color:{SOFT}'>{legend}</legend>{inner}</fieldset>")


def form(slot: str, mood: int, day: str) -> bytes:
    moods = _group("Mood", "".join(_choice("radio", "mood", str(n), f"{n} · {w}", n == mood) for n, w in MOODS.items()))
    head = {"am": "This morning", "pm": "Tonight"}.get(slot, "Today")
    parts = [f"<input type=hidden name=d value='{html.escape(day)}'><input type=hidden name=s value='{html.escape(slot)}'>", moods]
    if slot == "am":
        plan = coach.morning_plan(day)
        parts.append(_group("Today's goals (keep, untick, or add your own)",
                            "".join(_choice("checkbox", "g", g, g, True) for g in plan.get("suggested", []))))
        parts.append(f"<label for=own style='color:{SOFT}'>Your own goal (optional)</label><input id=own name=own maxlength=120 "
                     f"style='font:17px system-ui;min-height:44px;padding:0 12px;border:1px solid {LINE};border-radius:12px'>")
        if plan.get("watch"):
            parts.append(f"<p style='margin:0;color:{SOFT}'>Hermes: {html.escape(plan['watch'])}</p>")
        parts.append(_box("What might get in the way today?", "way", 3))
    elif slot == "pm":
        for i, g in enumerate(coach.goals_today(day)):
            parts.append(f"<input type=hidden name=gname{i} value='{html.escape(g, quote=True)}'>")
            parts.append(_group(html.escape(g), "".join(_choice("radio", f"r{i}", k, w, False) for k, w in RESULTS.items())))
        parts.append(_box("What got in the way?", "blocked", 3))
        parts.append(_box("What was easier than you expected?", "easier", 3))
    parts.append(_box("Your thoughts", "t", 7))
    return page("Diary", f"<h1 style='font:400 30px Georgia,serif;margin:0 0 6px'>{head}, {html.escape(day)}</h1>"
                f"<form method=post style='display:flex;flex-direction:column;gap:14px'>{''.join(parts)}"
                f"<button style='font:600 17px system-ui;min-height:48px;padding:12px 24px;border-radius:12px;border:0;"
                f"background:{BTN};color:#fff'>Save to my notes</button></form>")


def save_note(day: str, entry: str) -> Path:
    """Add one entry to the day's diary note (made on the first save). Returns its path."""
    OPEN.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    title = f"Diary · {day}"
    for p in OPEN.glob("*.md"):
        head, _, body = p.read_text().partition("\n")
        try:
            meta = json.loads(head)
        except ValueError:
            continue
        if meta.get("title") == title:
            meta["updated"] = now
            body = body.rstrip() + f"\n\n— {now[11:16]}\n" + entry
            break
    else:
        p = OPEN / f"{secrets.token_hex(8)}.md"
        meta, body = {"title": title, "created": now, "updated": now}, entry
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({k: meta[k] for k in ("title", "created", "updated", "when") if k in meta}) + "\n" + body)
    tmp.replace(p)
    return p


def save(mood: int, text: str, day: str) -> Path:
    """The first version's plain mood + diary (kept: links in already-sent emails use it)."""
    line = f"Mood: {mood}/5 ({MOODS[mood]})" if mood else ""
    return save_note(day, "\n\n".join(x for x in (line, text) if x))


def _t(f: dict, k: str, n: int = MAX_TEXT) -> str:
    return (f.get(k) or [""])[0].replace("\r\n", "\n").strip()[:n]


def handle(req, method: str, send) -> None:
    """GET: the form (records nothing). POST: save into the day's note (+ coach's day file for am/pm)."""
    q = parse_qs(urlsplit(req.path).query)
    slot = (q.get("s") or [""])[0] if (q.get("s") or [""])[0] in ("am", "pm") else ""
    if method == "GET":
        return send(req, 200, form(slot, _mood((q.get("m") or [""])[0]), _day((q.get("d") or [""])[0])))
    n = int(req.headers.get("Content-Length") or 0)
    if n <= 0 or n > MAX_BODY:
        return send(req, 413, page("Too long", "<p>That was too long to save. Try a shorter entry.</p>"))
    f = parse_qs(req.rfile.read(n).decode("utf-8", "replace"))
    slot = _t(f, "s", 2) if _t(f, "s", 2) in ("am", "pm") else ""
    day, mood, text = _day(_t(f, "d", 10)), _mood(_t(f, "mood", 1)), _t(f, "t")
    lines = []
    if slot:
        lines.append({"am": "Morning", "pm": "Night"}[slot])
    if mood:
        lines.append(f"Mood: {mood}/5 ({MOODS[mood]})")
    d = coach.load_day(day)
    if slot == "am":
        known = set(d.get("suggested", []))
        chosen = [g[:90] for g in f.get("g", []) if g in known] + ([_t(f, "own", 120)] if _t(f, "own", 120) else [])
        way = _t(f, "way")
        if chosen:
            lines.append("Goals:\n" + "\n".join(f"- {g}" for g in chosen))
        if way:
            lines.append(f"In the way: {way}")
        d.update(chosen=chosen, am={"mood": mood, "in_the_way": way, "at": datetime.datetime.now().isoformat(timespec="seconds")})
    elif slot == "pm":
        res = {}
        for i in range(5):
            g, r = _t(f, f"gname{i}", 90), _t(f, f"r{i}", 4)
            if g and r in RESULTS:
                res[g] = r
        blocked, easier = _t(f, "blocked"), _t(f, "easier")
        if res:
            lines.append("Goals:\n" + "\n".join(f"- {g}: {RESULTS[r]}" for g, r in res.items()))
        if blocked:
            lines.append(f"In the way: {blocked}")
        if easier:
            lines.append(f"Easier than expected: {easier}")
        d.update(pm={"results": res, "blocked": blocked, "easier": easier, "mood": mood,
                     "at": datetime.datetime.now().isoformat(timespec="seconds")})
    if text:
        lines.append(text)
    if len(lines) <= (1 if slot else 0):
        return send(req, 400, page("Nothing to save", "<p>Pick something or write something, then save.</p>"))
    if slot:
        coach.save_day(day, d)
    save_note(day, "\n\n".join(lines))
    print(f"journal: saved {slot or 'diary'} ({len(text)} chars)", flush=True)   # never the text
    return send(req, 200, page("Saved", f"<h1 style='font:400 30px Georgia,serif'>Saved</h1><p>It's in your notes.</p>"
                              f"<p><a href='{NOTES_URL}' style='color:{BTN}'>Open my notes</a></p>"))
