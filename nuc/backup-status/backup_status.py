#!/usr/bin/env python3
"""backup_status.py - how old is every backup copy in the replication map? One line per copy.

Run on the NUC:  python3 ~/learning-src/backup_status.py      (exit 1 if any copy is OLD, MISSING, FAILED or NONE)
Reads ~/nuc-homelab/replication.toml (ticket P2-DOC-replication-map-dataset-main-copy-backup).
Read-only: it looks at file times, the last log line and the newest git commit time. It never runs a backup and
never opens a Kopia repository, so it needs no password.

Statuses: OK, OLD (older than max_hours), FAILED (last log line says fail/error/refused), MISSING (log, folder or
repo not there), NONE (the map says there is no copy), ELSEWHERE (checked on another machine; not a fault),
ERROR (the check itself broke for that copy: vanished file, git timeout, bad map entry).

OUTCOME: drafted 2026-11-17 (test run then: 6 OK, 1 MISSING, 2 NONE, 1 ELSEWHERE). Applied 2026-12-02 by the
autopilot (ticket P2-API-backup-status-old-copy-map-line). Added then: the "git:" check, because the ai-stack code
copy is a bare repo; a push changes refs/heads/<branch> two levels down, which the "path:" check (folder + direct
children only) would not see. Commit time is used instead: it measures the newest pushed work.
Results of the 12-02 run are in the ticket History.
"""
import re
import subprocess
import sys
import time
import tomllib
from pathlib import Path

MAP = Path.home() / "nuc-homelab/replication.toml"
BAD_WORDS = re.compile(r"(?i)\b(fail\w*|error\w*|refus\w*)\b")


def last_line(p):
    """Last non-empty line of a text file, reading only its final 600 bytes ("" for an empty file)."""
    with open(p, "rb") as fh:
        size = p.stat().st_size
        fh.seek(max(0, size - 600))
        lines = fh.read().decode("utf-8", "replace").strip().splitlines()
    return lines[-1] if lines else ""


def newest_commit(repo):
    """Unix time of the newest commit on any branch of a (bare) git repo, or None if git cannot read it."""
    out = subprocess.run(["git", "--git-dir", str(repo), "log", "--all", "-1", "--format=%ct"],
                         capture_output=True, text=True, timeout=30)
    return int(out.stdout.strip()) if out.returncode == 0 and out.stdout.strip() else None


def status(check, max_hours):
    """(status word, detail) for one copy's check string."""
    kind, _, arg = check.partition(":")
    if kind == "none":
        return "NONE", "no copy"
    if kind == "elsewhere":
        return "ELSEWHERE", "checked on its own machine"
    p = Path(arg).expanduser()
    if not p.exists():
        return "MISSING", f"{arg} not found"
    if kind == "git":
        newest = newest_commit(p)
        if newest is None:
            return "MISSING", f"{arg} has no readable commits"
    else:
        newest = p.stat().st_mtime
        if kind == "path" and p.is_dir():
            newest = max([newest] + [c.stat().st_mtime for c in p.iterdir()])
    age = (time.time() - newest) / 3600
    if kind == "log":
        line = last_line(p)
        if BAD_WORDS.search(line):
            return "FAILED", f"{age:.0f}h ago, last line: {line[:90]}"
    return ("OK" if age <= max_hours else "OLD"), f"{age:.0f}h old (limit {max_hours}h)"


def main():
    """Print one line per copy in the map and a fault count; return 1 if any copy needs a look."""
    data = tomllib.loads(MAP.read_text(encoding="utf-8"))
    faults = 0
    for ds in data["dataset"]:
        for cp in ds.get("copy", []):
            # Per-copy guard (2026-12-02 audit): files-backup.sh prunes old household folders, so a child can vanish
            # between iterdir() and stat(); a git call can time out; a map entry can lack "check". Any of those
            # used to end the whole run with a traceback. Now that copy alone reports ERROR (counted as a fault).
            try:
                word, detail = status(cp["check"], cp.get("max_hours", 26))
            except (OSError, KeyError, subprocess.SubprocessError) as e:
                word, detail = "ERROR", f"{type(e).__name__}: {str(e)[:90]}"
            faults += word not in ("OK", "ELSEWHERE")
            print(f"{word:9} {ds.get('name', '?')[:48]:48} -> {cp.get('where', '?')[:60]}  [{detail}]")
    print(f"{faults} copies need a look")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
