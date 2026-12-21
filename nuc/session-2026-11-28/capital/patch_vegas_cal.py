"""patch_vegas_cal.py - one-off (2026-11-28, T1101): let vegas_events.write_calendars serve other cities.

Adds keyword arguments with the old Vegas values as defaults, so the Vegas cron is unchanged and
capital_events.py can call the same function. Every replacement is asserted to hit exactly once.
"""
from pathlib import Path

p = Path.home() / "learning-src/vegas_events.py"
s = p.read_text(encoding="utf-8")


def rep(old: str, new: str) -> None:
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)


rep("def write_calendars(events: list) -> None:",
    "def write_calendars(events: list, out_dir: Path | None = None, store_path: Path | None = None, city: str = \"Vegas\",\n"
    "                    region: str = \"Las Vegas area, NV\", page: str = PAGE, picks_label: str = \"Mom's picks\") -> None:")
rep("    store = json.loads(STORE.read_text()) if STORE.exists() else {}",
    "    # T1101 (2026-11-28): the keyword arguments let capital_events.py reuse this; defaults = the Vegas feeds.\n"
    "    out_dir, store_path = out_dir or OUT.parent, store_path or STORE\n"
    "    store = json.loads(store_path.read_text()) if store_path.exists() else {}")
rep("    STORE.write_text(json.dumps(store, indent=1, sort_keys=True))",
    "    store_path.write_text(json.dumps(store, indent=1, sort_keys=True))")
rep("""    for name, label, keep in [("picks", "Vegas: Mom's picks", lambda v: v["pick"]),
                              ("all", "Vegas: everything this week", lambda v: True)]:""",
    """    for name, label, keep in [("picks", f"{city}: {picks_label}", lambda v: v["pick"]),
                              ("all", f"{city}: everything this week", lambda v: True)]:""")
rep('"PRODID:-//tour.example.com//Vegas events//EN"', 'f"PRODID:-//tour.example.com//{city} events//EN"')
rep('"X-WR-CALDESC:Things to do around Las Vegas. Unofficial; each event links to its source."',
    'f"X-WR-CALDESC:Things to do around {region}. Unofficial; each event links to its source."')
rep('"Unofficial list from tour.example.com/vegas")', 'f"Unofficial list from {page.split(\'//\')[1].rstrip(\'/\')}")')
rep("f\"LOCATION:{_ics_text(v['place'] + ', Las Vegas area, NV')}\"", "f\"LOCATION:{_ics_text(v['place'] + ', ' + region)}\"")
rep('        out = OUT.parent / f"{name}.ics"', '        out = out_dir / f"{name}.ics"')
p.write_text(s, encoding="utf-8")
print("patched", p)
