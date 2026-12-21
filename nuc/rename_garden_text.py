#!/usr/bin/env python3
"""rename_garden_text.py - replace the old project name "Robin's Garden" with "Garden for All" in to-do TEXT (2026-11-21).

Jason 2026-11-21: "Juns garden is only garden for all ... please stop and remove any more references to Juns garden".
TEXT only: live names (garden-db, garden.example.net, garden-data, Garden WSL distro, ...) are
real identifiers and stay until a planned rename item changes the things themselves.
Kept on purpose (they quote real strings): the Caddy reply "Robin's Garden moved." and the Windows task name
"Robin's Garden keep running". Where the text means the retired PHP site, it becomes "old PHP garden".

    python3 rename_garden_text.py FILE [FILE ...]          dry run: counts per file
    python3 rename_garden_text.py --write FILE [FILE ...]  write (under ~/.todo-all.lock, backup in ~/archive/<date>/)

Variables: LOCK (shared with the /todo page and the to-do tools), KEEP (literal strings left alone),
PHP (patterns meaning the old PHP site), NAME (the old name, straight or curly apostrophe, with or without it).
Guard: item lines, Standard lines and line count must be identical before and after, else nothing is written.
"""
import contextlib
import re
import shutil
import sys
import time
from pathlib import Path

LOCK = Path.home() / ".todo-all.lock"
KEEP = ["\"Robin's Garden moved.\"", "Robin's Garden moved.", "Robin's Garden keep running"]
NAME = r"Robin['’]?s Garden"
PHP = [(re.compile(r"the PHP " + NAME), "the old PHP garden"), (re.compile(NAME + r" PHP"), "old PHP garden"),
       (re.compile(r"PHP " + NAME), "old PHP garden"),
       # "old Robin's Garden" always meant the retired PHP site, never Garden for All (found on the PC docs pass)
       (re.compile(r"\b([Oo])ld " + NAME), r"\1ld PHP garden"),
       (re.compile(r" \(" + NAME + r" too\)"), "")]


def fix(line: str) -> str:
    """One line with the old name replaced, KEEP strings untouched."""
    holes = {}
    for n, k in enumerate(KEEP):
        if k in line:
            holes[f"\x00{n}\x00"] = k
            line = line.replace(k, f"\x00{n}\x00")
    for rx, new in PHP:
        line = rx.sub(new, line)
    line = re.sub(NAME, "Garden for All", line)
    line = line.replace("Garden for All / Garden for All", "Garden for All")
    for h, k in holes.items():
        line = line.replace(h, k)
    return line


def main(argv):
    write = "--write" in argv
    files = [Path(a) for a in argv if not a.startswith("--")]
    with open(LOCK, "a") as fh:
        with contextlib.suppress(ImportError):   # the to-do lock exists on the NUC only; on Windows just edit
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX)
        for f in files:
            old = f.read_text(encoding="utf-8").split("\n")
            new = [fix(ln) for ln in old]
            changed = sum(a != b for a, b in zip(old, new))
            item_ids = lambda ls: [re.findall(r"\*\*(T\d{4,})\*\*", ln) for ln in ls]   # noqa: E731
            ok = (len(old) == len(new) and item_ids(old) == item_ids(new)
                  and sum(ln.startswith("Standard (read first)") for ln in old)
                  == sum(ln.startswith("Standard (read first)") for ln in new))
            left = sum(len(re.findall(NAME, ln)) for ln in new)
            print(f"{f.name}: {changed} lines changed, old name left {left} (kept literals), ok: {ok}")
            if write and ok and changed:
                bak = Path.home() / "archive" / time.strftime("%Y-%m-%d")
                bak.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, bak / (f.name + ".before-garden-rename"))
                tmp = f.with_suffix(f.suffix + ".tmp")
                tmp.write_text("\n".join(new), encoding="utf-8")
                tmp.replace(f)
                print("  written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
