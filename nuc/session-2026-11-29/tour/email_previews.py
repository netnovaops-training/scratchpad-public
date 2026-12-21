#!/usr/bin/env python3
"""email_previews.py - owner-only page of every scheduled email: when it goes out and what it looks like.

2026-11-29, Jason: "the email previews and schedules need to be updated". Writes
~/nuc-homelab/web/public/documents/emails/ (served at /documents/emails/, owner only: Caddy checks the sign-in
email before the folder is served). Builds nothing and sends nothing: it only shows copies that already exist
  * Friday letters: the .eml files preview_drafts.py saves on Thursday (~/email-outbox/<ISO week>/<person>.eml),
  * daily letters: the HTML heal_reminders.py keeps of each sent letter (~/email-outbox/daily/<date>-<am|pm>.html),
so running it costs no model calls. Email addresses never appear on the page (names only).
Cron: hourly at :25. Opted-out people (email-optout.json) are marked, never hidden.
"""
import datetime
import email
import email.policy
import html
import json
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = Path.home()
OUTBOX = HOME / "email-outbox"
OUT = HOME / "nuc-homelab/web/public/documents/emails"
SRC = HOME / "learning-src"
NY = ZoneInfo("America/New_York")

# what the crontab runs (2026-11-29): name, who, when (plain words), next-send function
def _next(now, weekday, hour, tz):
    """Next weekday/hour in tz after now (weekday None = every day)."""
    t = now.astimezone(ZoneInfo(tz))
    for add in range(0, 8):
        d = t + datetime.timedelta(days=add)
        if weekday is not None and d.weekday() != weekday:
            continue
        cand = d.replace(hour=hour, minute=0, second=0, microsecond=0)
        if cand > t:
            return cand
    return None


def schedule(now):
    fam = json.loads((SRC / "family-emails.json").read_text())
    rows = [("Morning letter (goals)", "Jason", "Every day 8:00 AM New York", _next(now, None, 8, "America/New_York"), "daily-am"),
            ("Night check-in", "Jason", "Every day 8:00 PM New York", _next(now, None, 20, "America/New_York"), "daily-pm")]
    for person, cfg in fam.items():
        tz = cfg.get("tz", "America/New_York")
        rows.append((f"Friday letter", person.capitalize(), f"Fridays 1:00 PM their time ({tz.split('/')[-1].replace('_', ' ')})",
                     _next(now, 4, 13, tz), person, cfg.get("paused_until")))
    rows.append(("Friday letter", "Casey", "Fridays 1:00 PM London", _next(now, 4, 13, "Europe/London"), "casey"))
    rows.append(("Thursday preview build", "Jason (Gmail drafts)", "Thursdays 12:00 PM New York", _next(now, 3, 12, "America/New_York"), ""))
    return rows


def html_of(eml: Path) -> str:
    msg = email.message_from_bytes(eml.read_bytes(), policy=email.policy.default)
    part = msg.get_body(preferencelist=("html", "plain"))
    body = part.get_content() if part else ""
    return body if part and part.get_content_type() == "text/html" else f"<pre>{html.escape(body)}</pre>"


def main():
    now = datetime.datetime.now(NY)
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        opted = set(json.loads((SRC / "email-optout.json").read_text()))
    except (OSError, ValueError):
        opted = set()
    week = (now + datetime.timedelta(days=(4 - now.weekday()) % 7)).strftime("%G-W%V")   # this Friday's ISO week
    previews = {}
    for eml in sorted((OUTBOX / week).glob("*.eml")) if (OUTBOX / week).exists() else []:
        name = f"{week}-{eml.stem}.html"
        (OUT / name).write_text(html_of(eml))
        previews[eml.stem] = name
    daily = sorted((OUTBOX / "daily").glob("*.html"))[-6:] if (OUTBOX / "daily").exists() else []
    for f in daily:
        (OUT / f"daily-{f.name}").write_text(f.read_text())
    rows = []
    for r in schedule(now):
        title, who, when, nxt, key = r[:5]
        paused = r[5] if len(r) > 5 else None
        if key.startswith("daily"):
            last = [f for f in daily if f.stem.endswith(key[-2:])]
            pv = f'<a href="daily-{last[-1].name}">Last one sent ({last[-1].stem[:10]})</a>' if last else "Kept from the next send on"
        elif key:
            pv = f'<a href="{previews[key]}">Preview for {week}</a>' if key in previews else "<b>No preview yet</b> (built Thursday 12 PM)"
        else:
            pv = "Puts the Friday previews in Gmail Drafts"
        flag = " · opted out" if key in opted else (f" · paused until {paused}" if paused else "")
        rows.append(f"<tr><td>{html.escape(title)}</td><td>{html.escape(who)}{flag}</td><td>{html.escape(when)}</td>"
                    f"<td>{nxt.strftime('%a %b %-d, %-I:%M %p %Z') if nxt else ''}</td><td>{pv}</td></tr>")
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Email previews</title>
<style>body{{font:19px/1.6 "Atkinson Hyperlegible",Verdana,sans-serif;max-width:900px;margin:0 auto;padding:24px max(16px,env(safe-area-inset-left));background:#FBFAF7;color:#1E1B18}}
table{{border-collapse:collapse;width:100%}}td,th{{text-align:left;padding:10px 8px;border-bottom:1px solid #D8D2C8;vertical-align:top}}
.wrap{{overflow-x:auto}}a{{color:#1D4C8A;font-weight:700}}h1{{font-size:30px;margin:0 0 4px}}p{{color:#4A443D}}</style>
<h1>Scheduled emails</h1><p>Updated {now.strftime('%b %-d, %-I:%M %p')} New York. Times are each email's next send. Previews are the saved copies that will go out.</p>
<div class="wrap"><table><tr><th>Email</th><th>To</th><th>Schedule</th><th>Next send</th><th>Preview</th></tr>{''.join(rows)}</table></div>"""
    tmp = OUT / ".index.tmp"
    tmp.write_text(page)
    tmp.replace(OUT / "index.html")
    print(f"{now:%Y-%m-%d %H:%M} previews: {len(previews)} friday, {len(daily)} daily")


if __name__ == "__main__":
    main()
