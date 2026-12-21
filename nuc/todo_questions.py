#!/usr/bin/env python3
"""todo_questions.py - write ~/nuc-homelab/QUESTIONS-OPEN.md: every open item whose Ask is unanswered and that is
marked "Blocked:" in TODO-ALL.md, grouped P1/P2/P3 with its section. Read-only on TODO-ALL.md.

2026-11-26: made with the to-do catch-up. 331 items were marked Blocked (no Answer, no recommended option in the
Ask); 64 more got a Default line instead. Rerun after answers land to refresh the file.
"""
import re

SRC = "/home/user/nuc-homelab/TODO-ALL.md"
DST = "/home/user/nuc-homelab/QUESTIONS-OPEN.md"
items, cur, sec = [], None, ["", ""]
for line in open(SRC, encoding="utf-8").read().split("\n"):
    if line.startswith("## "):
        sec[0] = line[3:].strip()
    if line.startswith("### "):
        sec[1] = line[4:].strip()
    m = re.match(r"\s*- \[( |x)\] \*\*(T\d+)\*\*\s*\[(P\d)\](.*)", line)
    if m:
        cur = {"open": m.group(1) == " ", "id": m.group(2), "p": m.group(3),
               "title": re.sub(r"^(\[[^\]]+\])*\s*", "", m.group(4).strip()),
               "ask": [], "ans": 0, "blocked": False, "where": f"{sec[0]} / {sec[1]}"}
        items.append(cur)
        continue
    if not cur:
        continue
    s = line.strip()
    if s.startswith("Ask:"):
        cur["ask"].append(s[4:].strip())
    elif s.startswith("Answer:"):
        cur["ans"] += 1
    elif s.startswith("Blocked:"):
        cur["blocked"] = True
qs = [i for i in items if i["open"] and i["blocked"] and len(i["ask"]) > i["ans"]]
out = ["# Open questions (generated from TODO-ALL.md by ~/learning-src/todo_questions.py)", "",
       'Answer in batches: on the /todo page, or tell Claude "answers: T0123 a, T0456 yes". Each answer becomes an',
       "Answer: line and unblocks that item. P1 first. Items not listed here have an answer or a Default.", ""]
for pr in ("P1", "P2", "P3"):
    sub = [x for x in qs if x["p"] == pr]
    out += [f"## {pr} ({len(sub)})", ""]
    for x in sub:
        out.append(f"- **{x['id']}** {x['title'][:110]}  _({x['where']})_")
        out += [f"  - {a[:400]}" for a in x["ask"][x["ans"]:]]
    out.append("")
open(DST, "w", encoding="utf-8").write("\n".join(out))
print("questions", len(qs), {p: sum(1 for x in qs if x["p"] == p) for p in ("P1", "P2", "P3")})
