"""patch_split_mail.py - one-off (2026-11-28): keep each city in its own email.

Jason 11-28: "My mom doesn't need events from NY and I dont need events from vegas". The Vegas Wednesday email
lost the "news stories to check by hand" lists (Vegas and Capital); capital_events.py now sends Jason his own
Capital District email (count, picks, Capital stories to check by hand). Run on the NUC.
"""
from pathlib import Path

L = Path.home() / "learning-src"


def patch(name: str, pairs: list) -> None:
    p = L / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, old[:70])
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
    print("patched", name)


patch("vegas_events.py", [(
    '''    # T1095: news stories that name a date this week but could not be pinned down; never shown on the pages
    for city, label in (("vegas", "Vegas"), ("capital", "Capital District")):
        _, unclear = news_events.for_week(city, start, start + timedelta(days=7))
        if unclear:
            lines += ["", f"{label} news stories to check by hand (not on the page):"]
            lines += [f"- {u['title']} ({u['reason']}) {u['url']}" for u in unclear[:15]]
''',
    '''    # No news "check by hand" list here (Jason 11-28: "I dont need events from vegas"); Capital has its own mail.
''')])

patch("capital_events.py", [
    ('''    print(f"{datetime.now():%Y-%m-%d %H:%M} wrote {len(events)} events, {len(top)} picks, problems={len(problems)}",
          flush=True)
''',
     '''    print(f"{datetime.now():%Y-%m-%d %H:%M} wrote {len(events)} events, {len(top)} picks, problems={len(problems)}",
          flush=True)
    if "--no-mail" not in sys.argv:
        mail_jason(events, top, problems, start, end)


def mail_jason(events: list, top: list, problems: list, start: datetime, end: datetime) -> None:
    """Jason's own Wednesday email (2026-11-28: he lives here; Vegas mail is about Mom's letter only):
    how many events, the picks, and Capital news stories that name a date this week but need a human look."""
    from email.message import EmailMessage
    import weekly_email
    lines = [f"{len(events)} things to do in the Capital District for the week of {start:%B %-d}:", PAGE, "", "Picks:"]
    lines += [f"- {datetime.fromisoformat(e['when']):%a %-I:%M %p}: {e['title']} ({e['place']})" for e in top]
    _, unclear = news_events.for_week("capital", start, end)
    if unclear:
        lines += ["", "News stories to check by hand (not on the page):"]
        lines += [f"- {u['title']} ({u['reason']}) {u['url']}" for u in unclear[:15]]
    if problems:
        lines += ["", "Sources that failed this week (the rest still went out):"] + problems
    msg = EmailMessage()
    msg["Subject"] = f"Capital District events ready: {len(events)} this week"
    msg["From"] = f"Jason <{weekly_email.GMAIL}>"
    msg["To"] = weekly_email.TO_JASON
    msg.set_content("\n".join(lines))
    weekly_email.smtp_send(msg)
    print("mailed Jason", flush=True)
'''),
    ('''    python3 capital_events.py           pull and write events.json + calendars''',
     '''    python3 capital_events.py           pull, write events.json + calendars, email Jason (Capital only)
    python3 capital_events.py --no-mail pull and write only'''),
    ('''No email (the Capital page has no weekly letter yet).''',
     '''Emails Jason the Capital week (his own city; the Vegas email is only about Mom's letter, 2026-11-28).'''),
])
