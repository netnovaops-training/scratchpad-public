#!/usr/bin/env python3
"""quarantine_check.py - tell Jason when the drop holds a file back (T0920 part b, 2026-11-21).

The drop (intake/scan.py) moves an infected file, or any file it could not scan, into
~/intake-unsorted/.quarantine/<time>-<sha8>/ with a WHY.txt. This runs hourly from cron, finds folders it has
not reported yet, and appends one line each to ~/quarantine.alert, which nuc_alert_mail.py (05:20 UTC, every
~/*.alert since 11-21) emails and then trashes. Nothing is ever moved, opened or deleted here.

    python3 ~/bin/quarantine_check.py          (cron hourly; prints nothing when there is nothing new)

Variables: QUARANTINE (the folder, env INTAKE_QUARANTINE_HOST to test), SEEN (~/.quarantine-seen: folder
names already reported, one per line), ALERT (~/quarantine.alert).
The alert line holds the time, state (infected / error), the signature or reason and the file NAME only,
never the sender's address or the file's contents.
OUTCOME 2026-11-21: tested with a fake quarantine folder (one new -> one line; second run -> nothing).
"""
import json
import os
from pathlib import Path

HOME = Path.home()
QUARANTINE = Path(os.environ.get("INTAKE_QUARANTINE_HOST", str(HOME / "intake-unsorted" / ".quarantine")))
SEEN = HOME / ".quarantine-seen"
ALERT = HOME / "quarantine.alert"


def one_line(value, limit: int = 160) -> str:
    """Untrusted text for one alert line: control characters (line breaks, tabs, escapes) become spaces; capped."""
    text = "".join(ch if ch.isprintable() else " " for ch in str(value))
    return text[:limit] + ("..." if len(text) > limit else "")


def main() -> int:
    if not QUARANTINE.is_dir():
        return 0
    seen = set(SEEN.read_text().split()) if SEEN.exists() else set()
    new = sorted(d for d in QUARANTINE.iterdir() if d.is_dir() and d.name not in seen)
    lines = []
    for d in new:
        try:
            why = json.loads((d / "WHY.txt").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            why = {}
        # T0962 (2026-11-21): the name (and the scanner detail) come from outside; a line break in an uploaded
        # file name used to start a new, fake line in the alert mail. one_line() keeps each on one line, capped.
        lines.append(f"{one_line(why.get('time', '?'))}  {one_line(why.get('state', '?'))}: "
                     f"{one_line(why.get('detail', '?'))}  file {one_line(why.get('name', '?'))}  (held in {d})")
    if lines:
        with ALERT.open("a", encoding="utf-8") as f:
            f.write("The drop held back these uploads (virus check). They are kept, not filed:\n"
                    + "\n".join(lines) + "\nLook in WHY.txt; delete or restore by hand.\n")
        with SEEN.open("a", encoding="utf-8") as f:
            f.write("".join(d.name + "\n" for d in new))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
