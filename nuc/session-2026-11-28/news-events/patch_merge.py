"""patch_merge.py - one-off (2026-11-28, T1095): the Wednesday pulls merge verified news events, and Jason's
Wednesday email lists the unclear ones for both cities. Run on the NUC; every replacement must hit exactly once."""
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


patch("vegas_events.py", [
    ('''                     ("shows", lambda: shows(start, end))]:''',
     '''                     ("shows", lambda: shows(start, end)),
                     ("news", lambda: news_events.for_week("vegas", start, end)[0])]:  # T1095'''),
    ("import weekly_email\n", "import weekly_email\n"),  # sanity: mail_jason imports it inside
    ('''HOME = Path.home()
OUT = HOME / "nuc-homelab/web/public/tour/vegas/events.json"''',
     '''HOME = Path.home()
sys.path.insert(0, str(HOME / "learning-src"))
import news_events  # noqa: E402  T1095: verified events from local news stories
OUT = HOME / "nuc-homelab/web/public/tour/vegas/events.json"'''),
    ('''    if problems:
        lines += ["", "Sources that failed this week (the rest still went out):"] + problems''',
     '''    # T1095: news stories that name a date this week but could not be pinned down; never shown on the pages
    for city, label in (("vegas", "Vegas"), ("capital", "Capital District")):
        _, unclear = news_events.for_week(city, start, start + timedelta(days=7))
        if unclear:
            lines += ["", f"{label} news stories to check by hand (not on the page):"]
            lines += [f"- {u['title']} ({u['reason']}) {u['url']}" for u in unclear[:15]]
    if problems:
        lines += ["", "Sources that failed this week (the rest still went out):"] + problems'''),
])
patch("capital_events.py", [
    ('''    jobs += [(lab, (lambda t: lambda: espn(*t, start, end))(t)) for t in TEAMS for lab in [t[2]]]''',
     '''    jobs += [(lab, (lambda t: lambda: espn(*t, start, end))(t)) for t in TEAMS for lab in [t[2]]]
    jobs += [("news", lambda: [{**e, "_geo": [f"{e['place']}, Capital District, New York"]}
                               for e in news_events.for_week("capital", start, end)[0]])]  # T1095'''),
    ('''import vegas_events as v  # noqa: E402''',
     '''import news_events  # noqa: E402
import vegas_events as v  # noqa: E402'''),
])
