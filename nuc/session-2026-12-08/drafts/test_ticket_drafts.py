#!/usr/bin/env python3
"""test_ticket_drafts.py LIB_DIR - tests for AI-drafted badges (tickets_lib.add_drafted / undraft / results drafted,
judge on drafted tags, brief digest ignoring drafts) and ticket_draft_badges.check() (2026-12-08). No AI call: runs
the real lib on a throwaway TICKETS_REPO in a temp folder, never the real tickets.
Run: python3 test_ticket_drafts.py ~/nuc-homelab/bin   -> "ALL PASS" or the failing checks."""
import importlib
import os
import pathlib
import sys
import tempfile

LIB = pathlib.Path(sys.argv[1]).resolve()
ok = True


def check(name, cond, info=""):
    """Print PASS/FAIL."""
    global ok
    ok &= bool(cond)
    print("PASS" if cond else "FAIL", name, "" if cond else info)


def refuses(name, fn, err):
    """PASS when fn() raises err."""
    try:
        fn()
        check(name, False, "no error")
    except err:
        check(name, True)


with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    (d / "tickets" / "closed").mkdir(parents=True)
    os.environ["TICKETS_REPO"] = str(d)   # throwaway ticket store, same pattern as test_ticket_judge.py
    sys.path.insert(0, str(LIB))
    tl = importlib.import_module("tickets_lib")
    tb = importlib.import_module("ticket_brief")
    td = importlib.import_module("ticket_draft_badges")
    name = tl.new("P3", "DOC", "Draft test ticket", issue="made by test_ticket_drafts.py")
    h0 = tb.digest(tl.read(name))
    t0 = tl.read(name)["text"]
    n = tl.add_drafted(name, [("good", "data", "Files  sync\nagain.", None, False),
                              ("good", "speed", "Pages load fast.", 91, True), ("left", "money", "Plan not cancelled.", None, False)])
    r = tl.results(tl.read(name))
    check("3 drafts written, whitespace collapsed", n == 3 and r[0]["text"] == "Files sync again.", r)
    check("all marked drafted", [x["drafted"] for x in r] == [True, True, True], r)
    check("measured draft keeps m score", (r[1]["score"], r[1]["source"]) == (91, "measured"), r[1])
    check("digest ignores drafted lines (no brief / Resolved redo)", tb.digest(tl.read(name)) == h0)
    tl.set_judged(name, 1, 82, "Sync shown working in the Closed evidence.")
    r = tl.results(tl.read(name))
    check("judge works on a drafted tag", (r[0]["score"], r[0]["source"], r[0]["drafted"], r[0]["why"]) ==
          (82, "judged", True, "Sync shown working in the Closed evidence."), r[0])
    check("digest still unchanged after judging a draft", tb.digest(tl.read(name)) == h0)
    tl.clear_judged(name, 1)
    check("rejudge on a drafted tag", tl.results(tl.read(name))[0]["score"] is None and "#data~ " in tl.read(name)["text"])
    refuses("refuses drafts on a ticket that has badges", lambda: tl.add_drafted(name, [("good", "ux", "More text.", None, False)]),
            tl.TicketError)
    tl.set_judged(name, 3, 40, "Plan still billed.")
    check("undraft removes 3 badges + Judge line", tl.undraft(name) == 3 and tl.read(name)["text"] == t0,
          tl.read(name)["text"][-300:])
    check("undraft again = 0", tl.undraft(name) == 0)
    n2 = tl.new("P3", "DOC", "Hand badge ticket", issue="made by test_ticket_drafts.py")
    tl.add_result(n2, "good", "data", "Jason wrote this.")
    check("hand badge not drafted", tl.results(tl.read(n2))[0]["drafted"] is False)
    check("undraft never touches hand badges", tl.undraft(n2) == 0 and len(tl.results(tl.read(n2))) == 1)
    refuses("refuses a bad kind", lambda: tl.add_drafted(name, [("good", "ufo", "Some text here.", None, False)]),
            tl.TicketError)
    refuses("refuses an empty list", lambda: tl.add_drafted(name, []), tl.TicketError)
    check("7 items cut to 6", tl.add_drafted(name, [("good", "data", f"Outcome number {i}.", None, False)
                                                    for i in range(7)]) == 6)
    # check(): the model answer gate
    g = td.check({"badges": [{"state": "Good", "kind": "data", "text": "Backups run nightly now."},
                             {"state": "left", "kind": "ufo", "text": "Bad kind dropped here."},
                             {"state": "good", "kind": "data", "text": "Backups run nightly now."},
                             {"state": "left", "kind": "money", "text": "short"},
                             {"state": "was-bad", "kind": "security", "text": "word " * 40}]})
    check("bad items dropped, case folded, dupes dropped, long text cut", [x[:2] for x in g] ==
          [("good", "data"), ("was-bad", "security")] and len(g[1][2]) <= 160, g)
    for bad, why in (({}, "no badges key"), ({"badges": []}, "empty"), ({"badges": "x"}, "not a list"),
                     ([], "not an object"), ({"badges": [{"state": "meh", "kind": "data", "text": "x" * 20}]}, "all bad")):
        refuses(f"malformed answer refused: {why}", lambda b=bad: td.check(b), ValueError)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
