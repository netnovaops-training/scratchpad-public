#!/usr/bin/env python3
"""restore_std_20261121.py - put each project's "Standard (read first)" line back (T0064, 2026-11-21).

FOUND: todo_merge.py dropped all 75 Standard lines on 11-17 23:26 (commit 5015a48, last good 13b591e) and nobody
noticed for 4 days. The line is the same for every project, so this inserts it right under every "### project"
heading that lacks it, and touches nothing else.

    python3 restore_std_20261121.py            dry run: counts only
    python3 restore_std_20261121.py --write    write (holds ~/.todo-all.lock; refuses unless items are unchanged)

Variables: TODO (the list; TODO_FILE env for a test copy), STD (the Standard line, taken from the last good
commit's text), LOCK (shared with the /todo page, todo_merge.py and todo_note.py).
OUTCOME 2026-11-21: see the T0064 Review line (counts before/after).
"""
import fcntl
import os
import sys
from pathlib import Path

TODO = Path(os.environ.get("TODO_FILE", str(Path.home() / "nuc-homelab" / "TODO-ALL.md")))
LOCK = Path.home() / ".todo-all.lock"
STD = ("Standard (read first): docs/PROJECT-STANDARD.md. Document it (step-by-step guide in docs/projects/, "
       "headers in the code), back up before every change, make the new version next to the old, test, swap only "
       "if better, keep the old version restorable for 30+ days. Never erase working code.")


def items(lines):
    """Number of item lines (the count that must not change)."""
    return sum(1 for ln in lines if ln.startswith("- [") and "**T" in ln)


def main():
    with open(LOCK, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        old = TODO.read_text(encoding="utf-8").split("\n")
        new, added = [], 0
        for i, ln in enumerate(old):
            new.append(ln)
            if ln.startswith("### ") and not (i + 1 < len(old) and old[i + 1].startswith("Standard (read first)")):
                new.append(STD)
                added += 1
        projects = sum(1 for ln in new if ln.startswith("### "))
        stds = sum(1 for ln in new if ln.startswith("Standard (read first)"))
        ok = items(new) == items(old) and stds == projects
        print(f"projects {projects} | Standard lines {stds - added} -> {stds} (+{added}) | items {items(old)} -> "
              f"{items(new)} | ok: {ok}")
        if ok and "--write" in sys.argv:
            tmp = TODO.with_suffix(".md.tmp")
            tmp.write_text("\n".join(new), encoding="utf-8")
            os.replace(tmp, TODO)
            print("written")
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
