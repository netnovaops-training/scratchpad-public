#!/usr/bin/env python3
"""todo_edit.py - close, retitle or annotate items in ~/nuc-homelab/TODO-ALL.md from a JSON spec on stdin.

2026-11-26 (drift catch-up). Spec: {"close": {"T0001": "evidence"}, "retitle": {"T0002": "new title"},
"note": {"T0003": "review text"}}. Close turns "- [ ]" into "- [x]" and adds "Review: (date) closed: <evidence>".
Retitle keeps the [P..][size].. tags. Prints what changed and any id it could not find. The caller backs up the
file first. OUTCOME 11-26: first version broke on shell quoting when sent inline; shipped as a file instead.
"""
import datetime
import json
import re
import sys

spec = json.load(sys.stdin)
day = datetime.date.today().isoformat()
path = "/home/user/nuc-homelab/TODO-ALL.md"
lines = open(path, encoding="utf-8").read().split("\n")
out, seen = [], set()
item = re.compile(r"(\s*)- \[( |x)\] \*\*(T\d+)\*\*\s*((?:\[[^\]]+\])*)\s*(.*)")
for line in lines:
    m = item.match(line)
    if not m:
        out.append(line)
        continue
    ind, state, tid, tags, _title = m.groups()
    if tid in spec.get("retitle", {}):
        line = f"{ind}- [{state}] **{tid}** {tags} {spec['retitle'][tid]}"
        seen.add(tid)
    if tid in spec.get("close", {}) and state == " ":
        out.append(line.replace("- [ ]", "- [x]", 1))
        out.append(f"{ind}  Review: ({day}) closed: {spec['close'][tid]}")
        seen.add(tid)
        continue
    out.append(line)
    if tid in spec.get("note", {}):
        out.append(f"{ind}  Review: ({day}) {spec['note'][tid]}")
        seen.add(tid)
want = set(spec.get("close", {})) | set(spec.get("retitle", {})) | set(spec.get("note", {}))
if want - seen:
    print("NOT FOUND or already closed:", sorted(want - seen))
open(path, "w", encoding="utf-8").write("\n".join(out))
print("changed", len(seen), sorted(seen))
