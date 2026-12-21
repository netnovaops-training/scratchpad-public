#!/usr/bin/env python3
"""crontab_to_newyork.py - convert the server user's crontab for the switch of the NUC clock to New York (T0169).

    crontab -u server -l | python3 crontab_to_newyork.py > new.txt      (sudo batch section 6 does this)

Reads the CURRENT crontab on stdin (so lines added after 2026-11-23 are kept) and changes only the lines that were
written in UTC on purpose; every other line was already meant as New York time (which is why the switch is wanted:
CRON_TZ was ignored, so e.g. the 07:30 money message went out at 02:30). Converted (UTC -> New York, EST):
  github_pull 1,11 -> 20,6 | github_merge 5,17 -> 0,12 | github_stable 30 5,17 -> 30 0,12 | weekly_updates (Tuesday
  10 AM check inside the script) 14,15 -> 10 | the finished 11-20 one-off runtime_bumps line is dropped.
A line already converted is left alone, so running it twice changes nothing. Exits 1 if no expected line is found
(then the caller keeps the old crontab).
"""
import sys

REPL = [
    ("CRON_TZ=America/New_York\n",
     "# 2026-11-23 (T0169): the NUC clock is New York time; this crontab is local time (CRON_TZ was ignored).\n"),
    ("0 1,11 * * * /usr/bin/python3 /home/user/learning-src/github_pull.py",
     "0 20,6 * * * /usr/bin/python3 /home/user/learning-src/github_pull.py"),
    ("0 5,17 * * * /usr/bin/python3 /home/user/learning-src/github_merge.py",
     "0 0,12 * * * /usr/bin/python3 /home/user/learning-src/github_merge.py"),
    ("30 5,17 * * * /usr/bin/python3 /home/user/learning-src/github_stable.py",
     "30 0,12 * * * /usr/bin/python3 /home/user/learning-src/github_stable.py"),
    ("0 14,15 * * 2 cd $HOME/learning-src", "0 10 * * 2 cd $HOME/learning-src"),
]
DROP = "0 6 20 11 * /bin/bash /home/user/learning-src/runtime_bumps_1am.sh"

text = sys.stdin.read()
hits = 0
for old, new in REPL:
    if old in text:
        text = text.replace(old, new)
        hits += 1
text = "".join(line for line in text.splitlines(keepends=True) if not line.startswith(DROP))
if hits == 0 and "github_pull.py" in text and "0 20,6 * * *" not in text:
    sys.stderr.write("no expected UTC line found: not converting\n")
    sys.exit(1)
sys.stdout.write(text)
sys.stderr.write(f"converted {hits} lines\n")
