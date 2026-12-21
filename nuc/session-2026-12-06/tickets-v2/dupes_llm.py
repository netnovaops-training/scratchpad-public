#!/usr/bin/env python3
"""dupes_llm.py - LOCAL model: find tickets that describe the same work, inside each address group. Report only.

Ticket: P2-OPS-ticket-system-v2-parts-1-n, part 3 (Jason: "look for duplicates ... mark it part I II").
Title-word matching (tickets.py dupes) found 4 pairs and missed the two weather-crash tickets, so this asks the
local model, one address group at a time (groups over 60 tickets are split), for sets of names that are the same
problem. Usage: python dupes_llm.py SNAPDIR BRIEFS_JSONL OUT_JSON [--model gemma4:12b]
Output: [{"group": address, "same": [names...], "why": "..."}]; nothing is merged here (merge = reviewed step).
OUTCOME: see README.md in this folder.
"""
import json
import pathlib
import re
import sys
import urllib.request
from collections import defaultdict

PROMPT = """Below are homelab tickets from one area, one per line as NAME | title | problem.
Find sets of 2 or more tickets that describe the SAME problem or the same piece of work (true duplicates, or one is
plainly a later copy of the other). Do not group tickets that are merely related or in the same area.
Answer JSON only: {{"sets": [{{"same": ["NAME", "NAME"], "why": "one short sentence"}}]}}. Empty list if none.

{rows}"""


def title(snap, name):
    p = pathlib.Path(snap) / f"{name}.md"
    m = re.search(r"^- \*\*Title:\*\* (.*)$", p.read_text(encoding="utf-8"), re.M) if p.exists() else None
    return m.group(1)[:140] if m else ""


def ask(model, prompt):
    body = {"model": model, "prompt": prompt, "format": "json", "stream": False,
            "options": {"temperature": 0.0, "num_ctx": 16384}}
    r = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(body).encode(),
                               headers={"Content-Type": "application/json"})
    return json.loads(json.load(urllib.request.urlopen(r, timeout=600))["response"])


def main():
    snap, briefs, out = sys.argv[1:4]
    model = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "gemma4:12b"
    groups = defaultdict(list)
    for line in pathlib.Path(briefs).read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        top = " > ".join(r["address"].split(" > ")[:2])
        groups[top].append(r)
    found = []
    for g, rs in sorted(groups.items()):
        for i in range(0, len(rs), 60):
            chunk = rs[i:i + 60]
            if len(chunk) < 2:
                continue
            names = {r["name"] for r in chunk}
            rows = "\n".join(f"{r['name']} | {title(snap, r['name'])} | {str(r.get('problem') or '')[:160]}"
                             for r in chunk)
            try:
                sets = ask(model, PROMPT.format(rows=rows)).get("sets", [])
            except Exception as e:  # one bad group must not stop the rest
                print(f"{g}: {type(e).__name__}")
                continue
            for s in sets:
                same = [n for n in s.get("same", []) if n in names]   # drop names the model made up
                if len(set(same)) >= 2:
                    found.append({"group": g, "same": sorted(set(same)), "why": str(s.get("why", ""))[:200]})
            print(f"{g} [{i // 60 + 1}]: {len(chunk)} tickets, {len(sets)} sets", flush=True)
    pathlib.Path(out).write_text(json.dumps(found, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(found)} duplicate sets -> {out}")


if __name__ == "__main__":
    main()
