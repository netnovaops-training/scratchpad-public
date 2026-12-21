"""Move one to-do item block (its "- [ ]" line + indented lines) to the end of a "#### " section.

T1057 step 4 (autopilot 2026-11-30). Usage: TODO_FILE=path python3 move_item.py T1057 "Business branch"
Why not todo_now.py: it rebuilds the whole Now block and moves it to the top of the file (tested on a copy
2026-11-30: +22 lines, 616 diff lines), while only one item needed to move.
Holds ~/.todo-all.lock like todo_note.py; writes a backup next to the list; refuses if the item or the
section is not found exactly once, or the item is already in that section (rerun = no change).
"""
import fcntl
import os
import re
import shutil
import sys
import time
from pathlib import Path

TODO = Path(os.environ.get("TODO_FILE", str(Path.home() / "nuc-homelab" / "TODO-ALL.md")))
ITEM = re.compile(r"^- \[[ xX]\] \*\*(T\d{4,})\*\*")


def block_end(lines, i):
    """Index after the item at i: its indented lines and blank lines until the next non-indented line."""
    j = i + 1
    while j < len(lines) and (lines[j].startswith("  ") or lines[j] == ""):
        j += 1
    while j > i + 1 and lines[j - 1] == "":  # leave trailing blanks in place
        j -= 1
    return j


def main(tid, section):
    with open(Path.home() / ".todo-all.lock", "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        lines = TODO.read_text(encoding="utf-8").split("\n")
        at = [i for i, l in enumerate(lines) if (m := ITEM.match(l)) and m.group(1) == tid]
        sec = [i for i, l in enumerate(lines) if l.startswith("#### ") and l[5:].startswith(section)]
        if len(at) != 1 or len(sec) != 1:
            sys.exit(f"item found {len(at)}x, section found {len(sec)}x: nothing changed")
        s = sec[0]
        s_end = next((k for k in range(s + 1, len(lines)) if lines[k].startswith("#")), len(lines))
        if s < at[0] < s_end:
            sys.exit("already in that section: nothing changed")
        a, b = at[0], block_end(lines, at[0])
        block = lines[a:b]
        rest = lines[:a] + lines[b:]
        s = next(i for i, l in enumerate(rest) if l.startswith("#### ") and l[5:].startswith(section))
        k = next((k for k in range(s + 1, len(rest)) if rest[k].startswith("#")), len(rest))
        while k > s + 1 and rest[k - 1] == "":
            k -= 1
        new = rest[:k] + block + rest[k:]
        shutil.copy2(TODO, f"{TODO}.bak-move-{time.strftime('%Y%m%d-%H%M%S')}")
        TODO.write_text("\n".join(new), encoding="utf-8")
        print(f"moved {tid} ({len(block)} lines) to '{lines[sec[0]][5:]}'")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
