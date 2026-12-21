#!/usr/bin/env python3
"""vegas_letter_patch.py - 2026-11-28 (T1092 step B): Mom's Friday letter gets "This week in Vegas".

Patches ~/learning-src/weekly_family.py in place (backup made by caller). Adds vegas_html(person, c): Mom only,
up to 5 picks from events.json (written Wednesday 11:00 by vegas_events.py) plus a link to the map page. Silent
(empty string) when the file is missing, older than 6 days, or has no picks, so the letter never breaks.
Thursday's preview_drafts.py builds Friday's copy from build(), so the section shows in Jason's preview too.
"""
from pathlib import Path

p = Path.home() / "learning-src" / "weekly_family.py"
s = p.read_text()
assert "def vegas_html" not in s
helper = '''def vegas_html(person: str, c: str) -> str:
    """Mom only: this week's picks around Las Vegas (T1092 step B, 2026-11-28; Jason: "pull events Wednesday at
    11 am for Fridays email refresh"). Reads events.json from vegas_events.py; returns "" if it is missing,
    stale (over 6 days) or empty, so a failed pull just leaves the section out."""
    if person != "mom":
        return ""
    import json
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    f = HOME / "nuc-homelab/web/public/tour/vegas/events.json"
    try:
        d = json.loads(f.read_text())
        if datetime.now(ZoneInfo("America/Los_Angeles")) - datetime.fromisoformat(d["updated"]) > timedelta(days=6):
            return ""
        top = [e for e in d["events"] if e.get("pick")][:5]
    except (OSError, ValueError, KeyError):
        return ""
    if not top:
        return ""
    lines = "".join(
        f'<div style="margin-top:8px"><b>{escape(datetime.fromisoformat(e["when"]).strftime("%A %-I:%M %p"))}</b>: '
        f'<a href="{escape(e["url"])}" style="color:{c}">{escape(e["title"])}</a>'
        f'<span style="color:{letter.MUTED}"> at {escape(e["place"])}{" (free)" if e.get("free") else ""}</span></div>'
        for e in top)
    return letter.row(f'<div style="font-size:13px;font-weight:600;color:{c}">This week in Vegas</div>'
                      f'<div style="font:400 20px/1.3 Georgia,serif;margin-top:2px">A few things you might enjoy</div>'
                      + lines
                      + f'<div style="margin-top:10px"><a href="https://tour.example.com/vegas/" style="color:{c};'
                        f'font-weight:600">See everything on the map ({len(d["events"])} this week)</a></div>')


def build(person: str, short: bool = False) -> str:
'''
anchor = "def build(person: str, short: bool = False) -> str:\n"
assert s.count(anchor) == 1
s = s.replace(anchor, helper)
old = '''                         + f'<a href="{p["link"]}/mentor/" style="color:{c}">' + ("열기" if ko else "Try it") + "</a>", 16)
            + letter.button('''
assert s.count(old) == 1
s = s.replace(old, old.replace("            + letter.button(", "            + vegas_html(person, c)\n            + letter.button("))
p.write_text(s)
print("patched")
