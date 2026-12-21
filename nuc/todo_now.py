#!/usr/bin/env python3
"""todo_now.py - build the "## Now" block at the top of ~/nuc-homelab/TODO-ALL.md (2026-11-26).

The /todo page (todo_api.py) treats "## X" as a computer, "### X" as a project, "#### X" as a section, so "## Now"
shows first. Items are MOVED (whole block: the "- [ ]" line plus its indented lines), never copied, so ids stay
unique. Also writes the workable rules into the intro (text before the first "## "). Rerunnable: an existing
"## Now" block is replaced, and items in it are put back before re-moving (so rerun = same result).
Usage: python3 todo_now.py now.json   (spec: {"projects": [{"name", "sections": [{"name", "ids": [...]}]}]})
"""
import json
import re
import sys

PATH = "/home/user/nuc-homelab/TODO-ALL.md"
RULES = """
**How to use this list (2026-11-26).** Start at **Now** (first block). Ask Claude "what should I work on": it offers
the first open, unblocked item in Now. Rules that keep every item workable:
- One item = at most 2 hours. Bigger items carry a "Next (2h max):" line: do that step, then write the next one.
- An item with an unanswered Ask has either a "Default:" line (work goes ahead with it) or a "Blocked:" line (skip
  it until answered). All blocked questions: QUESTIONS-OPEN.md (P1 first). Answer in batches.
- Done = tick the box and add "Review: (date) closed: <evidence>". Never delete items.
"""
spec = json.load(open(sys.argv[1], encoding="utf-8"))
lines = open(PATH, encoding="utf-8").read().split("\n")
first_h2 = next(i for i, l in enumerate(lines) if l.startswith("## "))
intro, body = lines[:first_h2], lines[first_h2:]
if not any("How to use this list (2026-11-26)" in l for l in intro):
    intro += RULES.strip("\n").split("\n") + [""]
# drop an old Now block (keep its items: they go back to the end of the file, then get re-moved below)
if body and body[0].strip() == "## Now":
    end = next((i for i in range(1, len(body)) if body[i].startswith("## ")), len(body))
    old = body[1:end]
    body = body[end:] + [""] + [l for l in old if not l.startswith("#")]
# cut item blocks out of the body
blocks, keep, cur = {}, [], None
for l in body:
    m = re.match(r"\s*- \[( |x)\] \*\*(T\d+)\*\*", l)
    if m:
        cur = m.group(2)
        if cur in blocks:   # 11-26: a duplicate T1013 silently replaced the first block; refuse instead
            sys.exit(f"duplicate id {cur}: renumber one first")
        blocks[cur] = [l]
        keep.append(("item", cur))
        continue
    if cur and (l.startswith("  ") and l.strip()):
        blocks[cur].append(l)
        continue
    cur = None
    keep.append(("line", l))
want = [i for p in spec["projects"] for s in p["sections"] for i in s["ids"]]
missing = [i for i in want if i not in blocks]
if missing:
    sys.exit(f"not found: {missing}")
now = ["## Now", ""]
for p in spec["projects"]:
    now += [f"### {p['name']}", ""]
    for s in p["sections"]:
        now += [f"#### {s['name']}"]
        for i in s["ids"]:
            now += [re.sub(r"^\s*", "", blocks[i][0])] + blocks[i][1:]
        now.append("")
rest = []
for kind, v in keep:
    if kind == "item":
        if v not in want:
            rest += blocks[v]
    else:
        rest.append(v)
open(PATH, "w", encoding="utf-8").write("\n".join(intro + now + rest))
print("Now:", len(want), "items moved")
