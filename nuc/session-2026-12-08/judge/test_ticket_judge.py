#!/usr/bin/env python3
"""test_ticket_judge.py LIB_DIR - tests for the AI judge storage (tickets_lib.set_judged / clear_judged / results
source + why), the brief digest ignoring judge edits, and ticket_judge.check() (2026-12-08). No AI call: runs the real
lib on a throwaway TICKETS_REPO in a temp folder, never the real tickets.
Run: python3 test_ticket_judge.py ~/nuc-homelab/bin   -> "ALL PASS" or the failing checks."""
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
    os.environ["TICKETS_REPO"] = str(d)   # throwaway ticket store, same pattern as test_tickets_result.py
    sys.path.insert(0, str(LIB))
    tl = importlib.import_module("tickets_lib")
    tb = importlib.import_module("ticket_brief")
    tj = importlib.import_module("ticket_judge")
    name = tl.new("P3", "DOC", "Judge test ticket", issue="made by test_ticket_judge.py")
    tl.add_result(name, "good", "speed", "Measured stays.", 92, measured=True)
    tl.add_result(name, "good", "data", "Typed stays.", 85)
    tl.add_result(name, "good", "reliability", "No score yet.")
    tl.add_result(name, "left", "money", "Not done.")
    t0 = tl.read(name)
    check("unscored() finds badges 3 and 4", [n for n, _ in tj.unscored(t0)] == [3, 4], tj.unscored(t0))
    h0 = tb.digest(t0)
    tl.set_judged(name, 3, 88, "Backups ran and a restore was tested.")
    r = tl.results(tl.read(name))
    check("judged score parsed with source + why", (r[2]["score"], r[2]["source"], r[2]["why"])
          == (88, "judged", "Backups ran and a restore was tested."), r[2])
    check("measured / typed sources", (r[0]["source"], r[1]["source"], r[3]["source"]) == ("measured", "typed", None), r)
    check("measured flag still set only for m", [x["measured"] for x in r] == [True, False, False, False])
    check("Judge line sits right after its Result line", "#reliability:88j No score yet.\n- Judge: (" in
          tl.read(name)["text"])
    check("digest ignores the judge edit (no brief / Resolved redo)", tb.digest(tl.read(name)) == h0)
    refuses("refuses judging a measured badge", lambda: tl.set_judged(name, 1, 50, "nope nope nope"), tl.TicketError)
    refuses("refuses judging a typed badge", lambda: tl.set_judged(name, 2, 50, "nope nope nope"), tl.TicketError)
    refuses("refuses badge 9", lambda: tl.set_judged(name, 9, 50, "nope nope nope"), tl.TicketError)
    refuses("refuses score 101", lambda: tl.set_judged(name, 4, 101, "nope nope nope"), tl.TicketError)
    refuses("clear refuses a typed badge", lambda: tl.clear_judged(name, 2), tl.TicketError)
    tl.clear_judged(name, 3)
    r = tl.results(tl.read(name))
    check("rejudge clears score and Judge line", r[2]["score"] is None and "Judge:" not in tl.read(name)["text"], r[2])
    check("text back to before judging", tb.digest(tl.read(name)) == h0 and tl.read(name)["text"] == t0["text"])
    check("a stray Judge line under a typed badge is not shown",
          tl.results({"history": ["Result: (2026-12-08 10:00) good #data:85 x",
                                  "Judge: (2026-12-08 10:01) #data 40 y y y"]})[0]["why"] == "")
    # check(): the model answer gate
    check("good answer accepted", tj.check({"score": 91, "why": "Tests pass and the page loads."}, "good")
          == (91, "Tests pass and the page loads."))
    check("float whole score ok", tj.check({"score": 75.0, "why": "Mostly done, one gap."}, "good")[0] == 75)
    check("long why cut to 160 at a word", len(tj.check({"score": 80, "why": "word " * 40}, "good")[1]) <= 160)
    check("'left' capped at 69", tj.check({"score": 95, "why": "Claims done but marked left."}, "left")[0] == 69)
    for bad, why in (({"score": "90", "why": "x" * 20}, "string score"), ({"score": 101, "why": "x" * 20}, "101"),
                     ({"score": 80}, "no why"), ({"score": 80, "why": "x" * 301}, "why too long"),
                     ({"score": True, "why": "x" * 20}, "bool score"), ([], "not an object"),
                     ({"score": 72.5, "why": "x" * 20}, "fraction")):
        refuses(f"malformed answer refused: {why}", lambda b=bad: tj.check(b, "good"), ValueError)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
