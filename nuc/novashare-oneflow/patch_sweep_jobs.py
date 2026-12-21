#!/usr/bin/env python3
"""patch_sweep_jobs.py - T1075 step 5b part 2 (autopilot 2026-11-28): the relay sweep retires old drop-job files.

Usage: python3 patch_sweep_jobs.py <intake folder>     (edits jobs.py, sweep.py, test_jobs.py in place)

Why: jobs.old_jobs() (step 2a) only LISTS job files older than 7 days; nothing called it, so
/srv/unsorted/.jobs grew by one small JSON file per drop forever (noted "Not done" on the 16:19 step 5a line).
What it adds:
  - jobs.retire_old(): moves each old job file into JOBS_DIR/.old/ (same filesystem, os.replace).
    Never deletes (house rule: never delete data); .old/ is outside the *.json glob, so read(), ETA and
    stuck_count no longer see retired jobs, and /status answers 404 for them as for a swept one.
  - sweep.py step 6 "house" also calls jobs.retire_old(); the count shows as jobs_retired in the sweep's say()
    line and in relay_meta last_sweep. A failure there is caught by _step() like every other sweep step.
  - test_jobs.py check 6b: the old file moves to .old/, a fresh one stays, a second run moves nothing.
Each edit is an exact text match; the script refuses to run twice (marker check) and writes nothing unless all
edits match.
"""
import pathlib
import sys

MARK = "def retire_old("

EDITS = {
    "jobs.py": [
        (
            '''def stuck_count() -> int:''',
            '''def retire_old(days: int = KEEP_DAYS) -> int:
    """Move job files older than `days` into JOBS_DIR/.old/ (never deletes). Returns how many moved.

    Called by sweep.py's house step every 10 minutes (T1075 step 5b, 2026-11-28). A symlink or a file that
    vanished between list and move is skipped; a second run right after moves 0 (test_jobs.py 6b).
    """
    moved = 0
    old_dir = JOBS_DIR / ".old"
    for f in old_jobs(days):
        try:
            if f.is_symlink():
                continue
            old_dir.mkdir(mode=0o700, exist_ok=True)
            os.replace(f, old_dir / f.name)
            moved += 1
        except OSError:
            continue                     # gone already, or busy: the next sweep tries again
    return moved


def stuck_count() -> int:''',
        ),
    ],
    "sweep.py": [
        (
            '''import audit
import devices
''',
            '''import audit
import devices
import jobs  # T1075 step 5b: house step retires drop-job files older than 7 days (moves, never deletes)
''',
        ),
        (
            '''"orphan_rows": 0, "busy": 0, "unknown": 0, "errors": 0}''',
            '''"orphan_rows": 0, "busy": 0, "unknown": 0, "errors": 0, "jobs_retired": 0}''',
        ),
        (
            '''        def house():
            audit.prune(now)
''',
            '''        def house():
            audit.prune(now)
            out["jobs_retired"] += jobs.retire_old()   # T1075: old drop-job JSON -> .jobs/.old/, never deleted
''',
        ),
    ],
    "test_jobs.py": [
        (
            '''check("old_jobs deleted nothing", old.exists())
''',
            '''check("old_jobs deleted nothing", old.exists())

# 6b. retire_old moves the old file into .old/, leaves a fresh one, and a second run moves nothing
fresh = jobs.JOBS_DIR / f"{jobs.new_id()}.json"
fresh.write_text("{}")
n1 = jobs.retire_old()
check("retire_old moved the 8-day-old job", n1 >= 1 and not old.exists()
      and (jobs.JOBS_DIR / ".old" / old.name).exists())
check("retire_old left the fresh job", fresh.exists())
check("retire_old second run moves 0", jobs.retire_old() == 0)
fresh.unlink()
''',
        ),
    ],
}


def main(folder: str) -> int:
    root = pathlib.Path(folder)
    if MARK in (root / "jobs.py").read_text(encoding="utf-8"):
        print("already patched (retire_old exists): nothing written")
        return 1
    new = {}
    for name, edits in EDITS.items():
        text = (root / name).read_text(encoding="utf-8")
        for old, rep in edits:
            if text.count(old) != 1:
                print(f"{name}: anchor found {text.count(old)} times, expected 1: nothing written")
                return 1
            text = text.replace(old, rep)
        new[name] = text
    for name, text in new.items():
        (root / name).write_text(text, encoding="utf-8")
        print(f"patched {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
