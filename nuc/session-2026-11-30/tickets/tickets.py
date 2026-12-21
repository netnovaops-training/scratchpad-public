#!/usr/bin/env python3
"""tickets.py - command line for the ticket system (~/nuc-homelab/tickets/, index TODO.md). 2026-12-01.

  tickets.py next [--skip FILE] [--json]  the ticket to work on now (In Progress > Next > highest Open);
                                          --skip passes over names listed in FILE (autopilot-skip.txt)
  tickets.py show NAME                    print one ticket
  tickets.py find WORDS                   search titles and names (open tickets)
  tickets.py new P2 SEC "Title" [--env PI] [--files ...] [--issue ...] [--repro ...] [--accept ...] [--plan ...]
                                          [--area ...] [--effort 30m]
  tickets.py status NAME Next|Open|"In Progress"|Blocked [why]
  tickets.py note NAME "what happened"    one dated History line
  tickets.py answer NAME N "text"         answer question N (1 = first)
  tickets.py close NAME "evidence"        Verified + checklist ticked + closed/ + DONE-LOG line
  tickets.py reopen NAME "why"
  tickets.py rename NAME [--pri P1] [--cat NET]    changes the name; references in other tickets follow
  tickets.py prompt NAME                  the Claude Code prompt for it
  tickets.py questions                    unanswered questions, most urgent first
  tickets.py index                        rebuild TODO.md
  tickets.py check                        every file has a valid name, heading and the required fields
 v2 (2026-12-06, P2-OPS-ticket-system-v2-parts-1-n; code in tickets_v2.py):
  tickets.py parts NAME [--scaffold]      list parts (or add the standard Before / Mid / After three)
  tickets.py part-add NAME "text" [--phase Before|Mid|After] [--effort 15m] [--skills "/a /b"]
  tickets.py part NAME N started|finished|skipped|error|"not started" ["evidence"]
  tickets.py resume                       every In Progress ticket and the part it is on (after a broken chat)
  tickets.py address NAME "example.com > abyss > /new"
  tickets.py tree                         open tickets as a tree, ranked, with shield + bolt badges
  tickets.py dupes [--min 0.5]            likely duplicate pairs by title words
  tickets.py db [PATH]                    SQLite copy for fast sorting (files stay the truth)
  tickets.py tags NAME [#tag ...]         show state + kind tags; with tags, store the kind tags (standard 15)
  tickets.py progress [#tag ...]          colored 1-of-n bars, filtered by tags (e.g. #unfinished #security)
  tickets.py followups [--write]          #unfinished tickets due a follow-up (part, missing, ETA); --write notes it
Names: [P0-P3]-[SEC|DB|API|OPS|UI|NET|BAK|DOC]-[short-slug]. Library: tickets_lib.py (same folder).
OUTCOME: see the session README (D:/scratchpad/nuc/session-2026-11-30/README.md, "Ticket system").
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import tickets_lib as tl  # noqa: E402
import tickets_v2 as tv  # noqa: E402

REQUIRED = ("Status", "Priority / Category", "Title", "Target Device / Env", "Affected Files", "Issue",
            "Reproduction Steps", "Acceptance Criteria", "Verification Gate")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    nx = sub.add_parser("next")
    nx.add_argument("--skip", default="", help="file of ticket names to pass over (first word per line)")
    nx.add_argument("--json", action="store_true", help="print name, title, status, file as JSON")
    sub.add_parser("questions")
    sub.add_parser("index")
    sub.add_parser("check")
    for c in ("show", "prompt"):
        sub.add_parser(c).add_argument("name")
    sub.add_parser("find").add_argument("words", nargs="+")
    n = sub.add_parser("new")
    n.add_argument("pri"), n.add_argument("cat"), n.add_argument("title")
    for opt in ("env", "files", "issue", "repro", "accept", "plan", "area", "effort", "slug"):
        n.add_argument(f"--{opt}", default="")
    s = sub.add_parser("status")
    s.add_argument("name"), s.add_argument("status"), s.add_argument("why", nargs="?", default="")
    for c, arg in (("note", "text"), ("close", "evidence"), ("reopen", "why")):
        p = sub.add_parser(c)
        p.add_argument("name"), p.add_argument(arg)
    a = sub.add_parser("answer")
    a.add_argument("name"), a.add_argument("n", type=int), a.add_argument("text")
    r = sub.add_parser("rename")
    r.add_argument("name"), r.add_argument("--pri"), r.add_argument("--cat")
    ps = sub.add_parser("parts")
    ps.add_argument("name"), ps.add_argument("--scaffold", action="store_true")
    pa = sub.add_parser("part-add")
    pa.add_argument("name"), pa.add_argument("text")
    pa.add_argument("--phase", default="Mid"), pa.add_argument("--effort", default="15m")
    pa.add_argument("--skills", default=None, help='space-separated, e.g. "/backend-design:audit /security-review"')
    pm = sub.add_parser("part")
    pm.add_argument("name"), pm.add_argument("n", type=int), pm.add_argument("mark")
    pm.add_argument("evidence", nargs="?", default="")
    sub.add_parser("resume")
    ad = sub.add_parser("address")
    ad.add_argument("name"), ad.add_argument("path")
    sub.add_parser("tree")
    du = sub.add_parser("dupes")
    du.add_argument("--min", type=float, default=0.5)
    dbp = sub.add_parser("db")
    dbp.add_argument("path", nargs="?", default=str(tl.REPO / "tickets.db"))
    tg = sub.add_parser("tags")
    tg.add_argument("name"), tg.add_argument("set", nargs="*")
    sub.add_parser("progress").add_argument("filter", nargs="*")
    sub.add_parser("followups").add_argument("--write", action="store_true")
    o = ap.parse_args()
    try:
        if o.cmd == "next":
            t = tl.next_ticket(tl.read_skip(o.skip) if o.skip else ())
            if o.json:
                import json
                print(json.dumps({"name": t["name"], "title": t["fields"].get("Title", ""),
                                  "status": t["fields"].get("Status", ""),
                                  "file": str(tl.ROOT / (t["name"] + ".md"))} if t else None))
            else:
                print(t["name"] + "  " + t["fields"].get("Title", "") if t else "nothing open")
        elif o.cmd == "show":
            print(tl.read(o.name)["text"])
        elif o.cmd == "prompt":
            print(tl.prompt(o.name))
        elif o.cmd == "find":
            words = [w.lower() for w in o.words]
            for t in tl.all_tickets():
                hay = (t["name"] + " " + t["fields"].get("Title", "")).lower()
                if all(w in hay for w in words):
                    print(f"{t['name']}  [{t['fields'].get('Status')}]  {t['fields'].get('Title', '')}")
        elif o.cmd == "new":
            print(tl.new(o.pri, o.cat, o.title, env=o.env, files=o.files, issue=o.issue, repro=o.repro,
                         acceptance=o.accept, plan=o.plan, area=o.area or "Inbox", effort=o.effort or "1h",
                         slug=o.slug))
        elif o.cmd == "status":
            tl.set_status(o.name, o.status, o.why)
        elif o.cmd == "note":
            tl.note(o.name, o.text)
        elif o.cmd == "answer":
            if not tl.answer(o.name, o.n - 1, o.text):
                raise tl.TicketError(f"{o.name} has no question {o.n}")
        elif o.cmd == "close":
            tl.close(o.name, o.evidence)
        elif o.cmd == "reopen":
            tl.reopen(o.name, o.why)
        elif o.cmd == "rename":
            print(tl.rename(o.name, o.pri, o.cat))
        elif o.cmd == "questions":
            for q in tl.questions():
                print(f"{q['id']}  {q['title']}")
                for a in q["asks"]:
                    print(f"    ? {a}")
        elif o.cmd == "index":
            with tl.locked():
                tl.build_index()
            print(f"wrote {tl.INDEX}")
        elif o.cmd == "parts":
            if o.scaffold:
                tv.scaffold(o.name)
            t = tl.read(o.name)
            print(f"{tv.badges(t)} {o.name}: {tv.where(t)}")
            for p in tv.parts(t):
                print(f"  [{p['mark']}] {p['n']}/{p['of']} {p['phase']} ({p['effort']}) {p['text']}"
                      f"  skills: {' '.join(p['skills']) or '-'}")
        elif o.cmd == "part-add":
            print(tv.part_add(o.name, o.text, o.phase, o.effort, o.skills.split() if o.skills else None))
        elif o.cmd == "part":
            tv.part_mark(o.name, o.n, o.mark, o.evidence)
        elif o.cmd == "resume":
            for t in sorted(tl.all_tickets(), key=tv.rank):
                if t["fields"].get("Status") in ("In Progress", "Next"):
                    print(f"#{tv.rank(t)[0]} {tv.badges(t)} {t['name']}: {tv.where(t)}")
        elif o.cmd == "address":
            tv.set_address(o.name, o.path)
        elif o.cmd == "tree":
            for line in tv.render_tree(tv.tree(tl.all_tickets())):
                print(line)
        elif o.cmd == "dupes":
            for j, a, b in tv.dupes(tl.all_tickets(), o.min):
                print(f"{j:.2f}  {a}  {b}")
        elif o.cmd == "db":
            print(f"wrote {tv.to_sqlite(o.path)} tickets to {o.path}")
        elif o.cmd == "tags":
            if o.set:
                tv.set_tags(o.name, o.set)
            print(" ".join(tv.tags(tl.read(o.name))))
        elif o.cmd == "progress":
            want = {w if w.startswith("#") else "#" + w for w in o.filter}
            for t in sorted(tl.all_tickets(), key=tv.rank):
                tg_ = tv.tags(t)
                if want <= set(tg_):
                    print(f"{tv.text_bar(t)}  {tv.badges(t)} {t['name']}  {' '.join(tg_)}")
        elif o.cmd == "followups":
            for name, msg in tv.followups(write=o.write):
                print(f"{name}: {msg}")
        elif o.cmd == "check":
            bad = 0
            for t in tl.all_tickets(closed=True):
                missing = [k for k in REQUIRED if k not in t["fields"]]
                head_ok = t["text"].startswith(f"# {t['name']}\n")
                if missing or not head_ok:
                    bad += 1
                    print(f"{t['name']}: missing {missing} heading_ok={head_ok}")
            print(f"checked {len(tl.all_tickets(closed=True))} tickets, {bad} with problems")
            sys.exit(1 if bad else 0)
    except tl.TicketError as e:
        sys.exit(f"refused: {e}")


if __name__ == "__main__":
    main()
