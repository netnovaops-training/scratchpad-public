#!/usr/bin/env python3
"""test_tickets_result.py LIB_DIR - tests for tickets_lib.add_result / results and `tickets.py result` (part 5/8,
2026-12-08). Runs the real lib on a throwaway TICKETS_REPO in a temp folder, never the real tickets.
Run: python3 test_tickets_result.py ~/nuc-homelab/bin   -> "ALL PASS" or the failing checks."""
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


with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    (d / "tickets" / "closed").mkdir(parents=True)
    os.environ["TICKETS_REPO"] = str(d)   # same pattern as test_tickets_next_skip.py: a throwaway ticket store
    sys.path.insert(0, str(LIB))
    tl = importlib.import_module("tickets_lib")
    name = tl.new("P3", "DOC", "Result test ticket", issue="made by test_tickets_result.py")
    t = tl.read(name)
    check("temp ticket lives in the temp folder", str(t["path"]).startswith(str(d)), t["path"])
    check("new ticket has no results", tl.results(t) == [])
    n = tl.add_result(name, "good", "security", "Login pages  answer\n404 now.")
    r = tl.results(tl.read(name))
    check("one result written, whitespace collapsed", n == 1 and r[0]["text"] == "Login pages answer 404 now."
          and r[0]["state"] == "good" and r[0]["kind"] == "security", r)
    for bad, why in ((("bad", "security", "x"), "bad state"), (("good", "magic", "x"), "bad kind"),
                     (("good", "data", "   "), "empty text"), (("left", "ux", "y" * 201), "text over 200")):
        try:
            tl.add_result(name, *bad)
            check(f"refuses {why}", False)
        except tl.TicketError:
            check(f"refuses {why}", True)
    for i in range(5):
        tl.add_result(name, "was-bad", "speed", f"Result {i}")
    try:
        tl.add_result(name, "good", "data", "seventh")
        check("refuses a 7th result", False)
    except tl.TicketError:
        check("refuses a 7th result", True)
    check("exactly 6 results kept", len(tl.results(tl.read(name))) == 6)
    txt = tl.read(name)["text"]
    check("a malformed Result line is skipped, not shown", tl.results({"history": ["Result: nonsense",
          "Result: (2026-12-08 10:00) good #ufo text"]}) == [])
    # 12-08 trophies: scores on the line
    n2 = tl.new("P3", "DOC", "Score test ticket", issue="made by test_tickets_result.py")
    tl.add_result(n2, "good", "data", "Typed score kept.", 85)
    tl.add_result(n2, "good", "speed", "Measured score kept.", 92, measured=True)
    tl.add_result(n2, "left", "money", "No score is fine.")
    r2 = tl.results(tl.read(n2))
    check("typed / measured / no score parsed", [(x["score"], x["measured"]) for x in r2] == [(85, False), (92, True), (None, False)], r2)
    check("score tag written as #kind:NN and #kind:NNm", "#data:85 Typed" in tl.read(n2)["text"] and "#speed:92m Measured" in tl.read(n2)["text"])
    for bad in (101, -1, "90"):
        try:
            tl.add_result(n2, "good", "ux", "x", bad)
            check(f"refuses score {bad!r}", False)
        except tl.TicketError:
            check(f"refuses score {bad!r}", True)
    check("old lines without a score still parse", tl.results({"history": ["Result: (2026-12-08 00:55) good #security Old line."]})[0]["score"] is None)
    check("every Result line is one line", all("\n" not in r["text"] for r in tl.results(tl.read(name))) and "404" in txt)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
