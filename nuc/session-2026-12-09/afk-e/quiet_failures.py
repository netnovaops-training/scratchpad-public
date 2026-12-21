#!/usr/bin/env python3
"""quiet_failures.py - cron jobs that keep failing without telling anyone (afk 2026-12-09).

pd_to_paperless.py crashed every 30 min for 5 days (12-04..12-09, 580 tracebacks) and notes_sync.py has logged
"directory not found" every hour since 11-15; both only wrote to their own log. This reads the logs written in the
last HOURS and lists the ones with at least MIN error lines in that window: count, size, time of the last one, file,
and the most repeated error line (digits folded, long tokens hidden, 110 chars). An error line's time = the nearest
timestamp at or above it, so errors from before the window are not counted (a first try without this listed
receipts-api + notes-api "Address already in use" from days ago). Error lines after a log's last timestamp (crash
output has none) count when they are among the last 2,000 lines; their time shows as "?".
Summary lines like "failed 0", "0 failed", "failed < 6 h" are not errors.
Read-only: tails each log (last 2 MB), writes nothing.
Run: ~/nuc-homelab/bin/quiet_failures.py [HOURS=24] [--min N=20]
"""
import collections
import re
import sys
import time
from pathlib import Path

HOME = Path.home()
DIRS = [HOME, HOME / "logs", HOME / "learning-src", HOME / "ticket-stats"]
ERR = re.compile(r"Traceback|\b[A-Z]\w*Error\b|(?<!\b0 )\bfailed\b(?![ =:]*0\b)(?! *<)", re.I)
STAMP = re.compile(r"(20\d\d)[-/](\d\d)[-/](\d\d)[ T_](\d\d):(\d\d)")
TOKEN = re.compile(r"[A-Za-z0-9_\-]{20,}")
TAIL = 2_000_000
UNDATED = 2000   # lines; ~1 day of a 30-min job that crashes with a 30-line traceback


def fold(line):
    """One error line as a group key: no numbers, long tokens hidden, short."""
    return re.sub(r"\d+", "#", TOKEN.sub("…", line.strip()))[:110]


def scan(path, since):
    """(error lines in the window, most repeated folded line, last error time or "?") for the tail of one log."""
    with open(path, "rb") as f:
        f.seek(max(0, path.stat().st_size - TAIL))
        lines = f.read().decode("utf-8", "replace").splitlines()
    hits, when, last_stamp = [], None, -1
    for i, x in enumerate(lines):
        m = STAMP.search(x)
        if m:
            when, last_stamp = time.mktime(time.strptime("-".join(m.groups()), "%Y-%m-%d-%H-%M")), i
        if ERR.search(x):
            hits.append((i, when, fold(x)))
    recent = len(lines) - UNDATED
    # in the window by its timestamp, or after the log's last timestamp (crash output carries none: the filer's
    # tracebacks sat under a 12-04 stamp for 5 days) and among the last UNDATED lines
    hits = [(w if w is not None and w >= since else None, h) for i, w, h in hits
            if (w is not None and w >= since) or (i > last_stamp and i >= recent)]
    last = max((w for w, _ in hits if w), default=None)
    top = collections.Counter(h for _, h in hits if not h.startswith("Traceback")).most_common(1)
    return (len(hits), top[0][0] if top else "Traceback",
            time.strftime("%m-%d %H:%M", time.localtime(last)) if last else "?")


def main(argv):
    low = int(argv.pop(argv.index("--min") + 1)) if "--min" in argv else 20
    hours = next((int(a) for a in argv if a.isdigit()), 24)
    since = time.time() - hours * 3600
    rows = []
    for d in DIRS:
        for p in d.glob("*.log"):
            try:
                if p.stat().st_mtime >= since:
                    n, top, last = scan(p, since)
                    if n >= low:
                        rows.append((n, p.stat().st_size // 1024, last, str(p).replace(str(HOME), "~"), top))
            except OSError:
                continue
    for n, kb, last, p, top in sorted(rows, reverse=True):
        print(f"{n:6}  {kb:6}K  last {last:11}  {p}\n        {top}")
    if not rows:
        print(f"no log written in the last {hours} h has {low}+ error lines")


if __name__ == "__main__":
    main(sys.argv[1:])
