#!/usr/bin/env python3
"""now_to_top.py - put the "## Now" block back in front of "## NUC" in ~/nuc-homelab/TODO-ALL.md (2026-11-26).

    python3 now_to_top.py            move it (holds ~/.todo-all.lock, like the page and todo_merge.py)

Why: todo_merge.py rewrites the list from its parsed tree in a fixed computer order (NUC, PC, Pi, NAS, All) and put
"## Now" (added 11-26) LAST, so the /todo page no longer showed Now first. This moves the block (from "## Now" to the
next "## " heading or the end) to just before "## NUC". Refuses unless the line multiset is identical afterwards.
OUTCOME 2026-11-26 10:35 autopilot: see the T1044-era Review line on the todo_merge item; run once after the merge.
"""
import fcntl
from collections import Counter
from pathlib import Path

TODO = Path.home() / "nuc-homelab" / "TODO-ALL.md"
with open(Path.home() / ".todo-all.lock", "w") as lk:
    fcntl.flock(lk, fcntl.LOCK_EX)
    lines = TODO.read_text(encoding="utf-8").split("\n")
    tops = [i for i, l in enumerate(lines) if l.startswith("## ")]
    now = [i for i in tops if lines[i].strip() == "## Now"]
    nuc = [i for i in tops if lines[i].strip() == "## NUC"]
    if len(now) != 1 or len(nuc) != 1:
        raise SystemExit("need exactly one ## Now and one ## NUC; nothing changed")
    a = now[0]
    if a < nuc[0]:
        raise SystemExit("Now is already before NUC; nothing changed")
    nxt = [i for i in tops if i > a]
    b = nxt[0] if nxt else len(lines)
    block = lines[a:b]
    while block and block[-1] == "":
        block.pop()
    rest = lines[:a] + lines[b:]
    n = rest.index("## NUC")
    new = rest[:n] + block + [""] + rest[n:]
    if Counter(l for l in new if l) != Counter(l for l in lines if l):
        raise SystemExit("line check failed; nothing changed")
    TODO.write_text("\n".join(new), encoding="utf-8")
    print("moved Now block (%d lines) before ## NUC" % len(block))
