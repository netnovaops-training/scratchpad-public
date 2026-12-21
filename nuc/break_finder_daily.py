#!/usr/bin/env python3
"""break_finder_daily.py - run the break-finder every day and flag only paths that NEWLY went missing (T0004 step 5).

Runs ~/learning-src/break_finder.py (read-only, T0003) unchanged, reads the CSV it writes, and compares the
MISSING rows (source, named_in, path) with the set saved by the previous run in
~/nuc-homelab/audit/break-finder/missing-known.json. Rows that are new since then are appended to
~/break-finder.alert, which nuc_alert_mail.py (cron 05:20) emails to Jason and trashes. Already-known misses
are tracked on T0003 and are not mailed again every day (Jason 11-18: "only send emails when there's a failure").
The saved set is replaced by today's set, so a path that is fixed and later breaks again is mailed again.
First run (no saved set): records the baseline and mails nothing.

Usage: python3 break_finder_daily.py     (cron 10 5 * * *, before nuc_alert_mail.py at 05:20)
OUTCOME: (2026-11-18 autopilot) first version; see the T0004 Review line for the test runs.
"""
import csv
import json
import pathlib
import re
import subprocess
import sys
import time

HOME = pathlib.Path.home()
FINDER = HOME / "learning-src" / "break_finder.py"
KNOWN = HOME / "nuc-homelab" / "audit" / "break-finder" / "missing-known.json"
ALERT = HOME / "break-finder.alert"


def run_finder():
    """Run break_finder.py and return the CSV path it reports on stdout ("... -> <csv>")."""
    out = subprocess.run([sys.executable, str(FINDER)], capture_output=True, text=True, timeout=900).stdout
    m = re.search(r"-> (\S+\.csv)", out)
    if not m:
        raise SystemExit("break_finder.py printed no CSV path:\n" + out[-2000:])
    return pathlib.Path(m.group(1))


def missing_rows(csv_path):
    """Set of (source, named_in, path) rows whose status is MISSING."""
    with open(csv_path, newline="", encoding="utf-8") as fh:
        return {(r["source"], r["named_in"], r["path"]) for r in csv.DictReader(fh) if r["status"] == "MISSING"}


def main():
    """Compare today's MISSING set with the saved one; alert on the new rows; save today's set."""
    now = missing_rows(run_finder())
    first = not KNOWN.exists()
    known = set() if first else {tuple(r) for r in json.loads(KNOWN.read_text(encoding="utf-8"))}
    new = sorted(now - known)
    stamp = time.strftime("%F %T")
    if new and not first:
        lines = ["break-finder: %d path(s) newly MISSING since the last run (T0003 / T0004 step 5):" % len(new)]
        lines += ["  %s | named in %s | %s" % r for r in new]
        with open(ALERT, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    KNOWN.write_text(json.dumps(sorted(now), indent=1), encoding="utf-8")
    print("[%s] %d MISSING, %d new%s" % (stamp, len(now), len(new), " (baseline run, nothing mailed)" if first else ""))


if __name__ == "__main__":
    main()
