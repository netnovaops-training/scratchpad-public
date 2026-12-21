"""patch_p5_backend.py - part 5/8 back end: Result badges (P2-UI-one-ticket-app-beta, 2026-12-08). Run on the NUC.
1. tickets_lib: RESULT_STATES / RESULT_KINDS, results(t) parser, add_result(name, state, kind, text).
2. tickets.py: `result NAME STATE KIND TEXT` and `result NAME --list`; `close` prints how many results it has.
3. add_results.py: thin batch wrapper over add_result (same JSON input as before).
4. progress_page rows: "res" [[state, kind], ...]; beta_preview ticket payload: "results"."""
import pathlib

H = pathlib.Path.home()
B = H / "nuc-homelab/bin"


def patch(p, pairs):
    """Replace each old string (exactly once) and write."""
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (p.name, old[:70])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", p.name)


patch(B / "tickets_lib.py", [(
    "def answer(name, qi, text):",
    '''RESULT_STATES = ("good", "was-bad", "left")
RESULT_KINDS = ("security", "speed", "reliability", "money", "data", "ux")
RESULT_RE = re.compile(r"^Result: \\((\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2})\\) (good|was-bad|left) #(\\w+) (.+)$")
RESULT_MAX = 6


def results(t):
    """Part 5/8 (12-08): the ticket's Result badges from its History lines
    `Result: (YYYY-MM-DD HH:MM) <good|was-bad|left> #<kind> <sentence>` -> [{date, state, kind, text}], oldest first.
    Lines that do not match (or an unknown kind) are skipped; at most RESULT_MAX."""
    out = []
    for h in t["history"]:
        m = RESULT_RE.match(h)
        if m and m.group(3) in RESULT_KINDS:
            out.append({"date": m.group(1), "state": m.group(2), "kind": m.group(3), "text": m.group(4).strip()})
    return out[:RESULT_MAX]


def add_result(name, state, kind, text):
    """Write one Result History line (a badge: state = colour, kind = decal). Refuses a bad state or kind, empty or
    over-200-char text, and a 7th result. Same lock + History writer as note(). Returns the new count."""
    text = re.sub(r"\\s+", " ", text or "").strip()
    if state not in RESULT_STATES:
        raise TicketError(f"state one of {', '.join(RESULT_STATES)}")
    if kind not in RESULT_KINDS:
        raise TicketError(f"kind one of {', '.join(RESULT_KINDS)}")
    if not text or len(text) > 200:
        raise TicketError("result text: one sentence, 1 to 200 characters")
    with locked():
        t = read(name)
        n = len(results(t))
        if n >= RESULT_MAX:
            raise TicketError(f"{name} already has {RESULT_MAX} results (the most a ticket shows)")
        write(t["path"], _add_history(t["text"], f"Result: ({stamp()}) {state} #{kind} {text}"))
        build_index()
    return n + 1


def answer(name, qi, text):''')])

patch(B / "tickets.py", [
    ('''    a = sub.add_parser("answer")\n''',
     '''    rs = sub.add_parser("result", help="add a Result badge (part 5/8): STATE good|was-bad|left, KIND "
                                       "security|speed|reliability|money|data|ux, one sentence; or --list")
    rs.add_argument("name"), rs.add_argument("state", nargs="?"), rs.add_argument("kind", nargs="?")
    rs.add_argument("text", nargs="?"), rs.add_argument("--list", action="store_true")
    a = sub.add_parser("answer")\n'''),
    ('''        elif o.cmd == "answer":\n''',
     '''        elif o.cmd == "result":
            if o.list:
                for r in tl.results(tl.read(o.name)):
                    print(f"{r['date']}  {r['state']:<7} #{r['kind']:<11} {r['text']}")
            elif not (o.state and o.kind and o.text):
                raise tl.TicketError("usage: tickets.py result NAME STATE KIND \\"one sentence\\"  (or --list)")
            else:
                print(f"{o.name}: {tl.add_result(o.name, o.state, o.kind, o.text)} result(s)")
        elif o.cmd == "answer":\n'''),
    ('''            tl.close(o.name, o.evidence)
            report(o.name)\n''',
     '''            tl.close(o.name, o.evidence)
            report(o.name)
            n = len(tl.results(tl.read(o.name)))   # part 5/8: badges come only from real Result lines
            print(f"{n} result badge(s)." + ("" if n else f" Add what it changed: tickets.py result {o.name} "
                                             "good|was-bad|left security|speed|reliability|money|data|ux \\"sentence\\""))\n'''),
])

(B / "add_results.py").write_text('''#!/usr/bin/env python3
"""add_results.py < results.json - write several "Result:" badge lines at once (2026-12-08).

Input: {"TICKET-NAME": [["good", "security", "text"], ...], ...}. Since part 5/8 (12-08) this is a thin wrapper over
tickets_lib.add_result() (the same checks as `tickets.py result`: state good|was-bad|left, kind security|speed|
reliability|money|data|ux, one sentence up to 200 chars, at most 6 per ticket). Stops at the first refusal.
"""
import json
import sys

sys.path.insert(0, "/home/user/nuc-homelab/bin")
import tickets_lib as tl  # noqa: E402

for name, rows in json.load(sys.stdin).items():
    for st, kind, text in rows:
        n = tl.add_result(name, st, kind, text)
    print(f"{name}: {n} result(s)")
''')
print("rewrote add_results.py")

patch(H / "learning-src/progress_page.py", [(
    '''"dev": tv.device(t), "fixed": _fixed(f.get("ID", "")) if t["closed"] else ""})''',
    '''"dev": tv.device(t), "fixed": _fixed(f.get("ID", "")) if t["closed"] else "",
                    "res": [[r["state"], r["kind"]] for r in tl.results(t)]})''')])

patch(H / "learning-src/beta_preview.py", [(
    '''        if t["closed"]:   # round 8: the Resolved note''',
    '''        import tickets_lib
        out["results"] = tickets_lib.results(t)   # part 5/8: the six badges (real Result lines only)
        if t["closed"]:   # round 8: the Resolved note''')])
