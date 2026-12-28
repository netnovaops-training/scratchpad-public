#!/usr/bin/env python3
"""history.py (12-22, Jason: "keep Hermes memory so we can align"): everything true or likely about each person's work and school that is NOT on the resume.
reserve-<who>.json (private, not in git) -> history.md in that person's private KB (Hermes and Claude find it with kb_search) and match(): what a new job could use.
status: yes = in their own papers; ask = seen in e-mail only, the person must confirm before it is used anywhere. Nothing here reaches a resume by itself."""
import json, os, sys
from pathlib import Path
T = Path(__file__).resolve().parent
def load(who):
    f = T / f"reserve-{who}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []
def match(who, want, title=""):
    """Records that fit what this job asks for, best first."""
    W = set(want); t = title.lower(); r = [(len(W & set(x["tags"])) + 2 * any(w in t for w in x.get("titles", [])), x) for x in load(who)]
    return [x for n, x in sorted(r, key=lambda p: (-p[0], p[1]["status"] != "yes")) if n and x["status"] in ("yes", "ask")][:4]
def lines(who, want, title=""):
    """For the answer sheet: kept apart so nothing unconfirmed can be pasted as fact."""
    m = match(who, want, title); say = lambda x: x["text"] + (f" ({x['when']})" if x["when"] else "")   # noqa: E731
    yes, ask = [say(x) for x in m if x["status"] == "yes"], [say(x) for x in m if x["status"] == "ask"]
    return ("- **Also in your own papers, not on the resume:** " + "; ".join(yes) + "\n" if yes else "") + ("- **[YOU] Seen in your email. Is it true, and what were the dates?** " + "; ".join(ask) + "\n" if ask else "")
def write(who, kb):
    L = load(who); o = ["# More history, not on the resume", "", "Use to tailor a job when it fits. \"Check first\" items need the person's yes before anyone uses them. Never add a date, title or number that is not here.", ""]
    for s, h in (("yes", "In their own papers"), ("ask", "Check first: seen in e-mail only")):
        o += [f"## {h}", ""] + [f"- {x['text']}" + (f" | {x['when']}" if x["when"] else "") + (f" | {x['where']}" if x.get("where") else "") + f" | fits: {', '.join(x['tags'])} | source: {x['src']}" for x in L if x["status"] == s] + [""]
    s = "\n".join(o); (kb / "history.md").write_text(s, encoding="utf-8"); print(json.dumps({"step": "history", "who": who, "records": len(L), "check_first": sum(x["status"] == "ask" for x in L), "bytes": len(s.encode())}))
if __name__ == "__main__":
    for who, kb in (("jason", "career-kb"), ("mom", "career-kb-mom")): write(who, Path.home() / kb)
