#!/usr/bin/env python3
"""patch_emails.py LEARNING_SRC -- 2026-11-29, Jason: "the email previews and schedules need to be updated".

Found: preview_drafts.py (Thursday build + Gmail draft previews, 2026-11-12) is no longer in the crontab (lost with
the 11-15 home wipe), so Friday's emails were built on Friday with no preview; the journal page's "Open my notes"
still pointed at the dead zapto name. Changes (each replace is checked):
  * journal_email.py: notes link -> example.com.
  * heal_reminders.py: each daily letter that is sent is also kept as HTML in ~/email-outbox/daily/ (for the
    owner-only preview page, email_previews.py).
  * weekly_family.py: vegas_html() becomes the city box for two people: Mom gets Vegas (as before), Jason gets the
    Capital District picks plus a line to the Support page. Same freshness rule (over 6 days old = left out).
"""
import sys
from pathlib import Path

src = Path(sys.argv[1])


def patch(name, pairs):
    p = src / name
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (name, a[:60])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8")
    print("patched", name)


patch("journal_email.py", [('NOTES_URL = "https://example.org/jason/notes"',
                            'NOTES_URL = "https://example.com/jason/notes"  # 2026-11-29: zapto has no DNS since 11-28')])

patch("heal_reminders.py", [("""    plain, page = letter(day, subject, text, slot)
""", """    plain, page = letter(day, subject, text, slot)
    keep = HOME / "email-outbox" / "daily"   # 2026-11-29: a copy for the owner-only preview page (email_previews.py)
    keep.mkdir(parents=True, exist_ok=True)
    (keep / f"{day.isoformat()}-{slot}.html").write_text(page)
""")])

patch("weekly_family.py", [
    ('''    if person != "mom":
        return ""
    import json
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    f = HOME / "nuc-homelab/web/public/tour/vegas/events.json"
    try:
        d = json.loads(f.read_text())
        if datetime.now(ZoneInfo("America/Los_Angeles")) - datetime.fromisoformat(d["updated"]) > timedelta(days=6):''',
     '''    # 2026-11-29 (Jason: "add tour content" to the emails): Jason gets the Capital District box + Support link.
    city = {"mom": ("vegas", "This week in Vegas", "America/Los_Angeles", ""),
            "jason": ("capital", "This week in the Capital District", "America/New_York",
                      "https://tour.example.com/capital/support/")}.get(person)
    if not city:
        return ""
    import json
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    f = HOME / f"nuc-homelab/web/public/tour/{city[0]}/events.json"
    try:
        d = json.loads(f.read_text())
        if datetime.now(ZoneInfo(city[2])) - datetime.fromisoformat(d["updated"]) > timedelta(days=6):'''),
    ('''    return letter.row(f'<div style="font-size:13px;font-weight:600;color:{c}">This week in Vegas</div>\'''',
     '''    support = (f'<div style="margin-top:8px"><a href="{city[3]}" style="color:{c};font-weight:600">'
               f'Support groups, meetings and help lines near you</a></div>') if city[3] else ""
    return letter.row(f'<div style="font-size:13px;font-weight:600;color:{c}">{city[1]}</div>\''''),
    ('''                      + f'<div style="margin-top:10px"><a href="https://tour.example.com/vegas/" style="color:{c};'
                        f'font-weight:600">See everything on the map ({len(d["events"])} this week)</a></div>')''',
     '''                      + f'<div style="margin-top:10px"><a href="https://tour.example.com/{city[0]}/" style="color:{c};'
                        f'font-weight:600">See everything on the map ({len(d["events"])} this week)</a></div>' + support)'''),
])
