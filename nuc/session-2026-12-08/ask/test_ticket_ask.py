#!/usr/bin/env python3
"""test_ticket_ask.py LIB_DIR - tests for Ask Hermes storage (tickets_lib.add_ask / set_answer / asks), the brief
digest ignoring asks, and ticket_ask.clean() (2026-12-08, beta part 6/8). No AI call, no Paperless call: runs the
real lib on a throwaway TICKETS_REPO in a temp folder, never the real tickets.
Run: python3 test_ticket_ask.py ~/nuc-homelab/bin   -> "ALL PASS" or the failing checks."""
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
    os.environ["TICKETS_REPO"] = str(d)
    sys.path.insert(0, str(LIB))
    tl = importlib.import_module("tickets_lib")
    tb = importlib.import_module("ticket_brief")
    ta = importlib.import_module("ticket_ask")
    name = tl.new("P3", "DOC", "Ask test ticket", issue="made by test_ticket_ask.py")
    h0 = tb.digest(tl.read(name))
    check("no asks on a new ticket", tl.asks(tl.read(name)) == [])
    n = tl.add_ask(name, "Why does   the\nbackup fail?")
    a = tl.asks(tl.read(name))
    check("ask written, whitespace collapsed, unanswered", n == 1 and a[0]["q"] == "Why does the backup fail?"
          and a[0]["answer"] == "" and a[0]["at"] == "", a)
    check("digest ignores asks (no brief / Resolved redo)", tb.digest(tl.read(name)) == h0)
    tl.add_ask(name, "Second question?")
    tl.set_answer(name, 1, "Because the disk was full. See #12.")
    a = tl.asks(tl.read(name))
    check("answer lands on ask 1 only", a[0]["answer"] == "Because the disk was full. See #12." and a[0]["at"]
          and a[1]["answer"] == "", a)
    check("Hermes line sits right after its Ask line", "Why does the backup fail?\n- Hermes: (" in tl.read(name)["text"])
    refuses("refuses answering ask 1 twice", lambda: tl.set_answer(name, 1, "again"), tl.TicketError)
    refuses("refuses ask 9", lambda: tl.set_answer(name, 9, "x"), tl.TicketError)
    refuses("refuses an empty question", lambda: tl.add_ask(name, "   "), tl.TicketError)
    refuses("refuses a 1001-char question", lambda: tl.add_ask(name, "q" * 1001), tl.TicketError)
    refuses("refuses an empty answer", lambda: tl.set_answer(name, 2, " "), tl.TicketError)
    tl.set_answer(name, 2, "word " * 400)
    a = tl.asks(tl.read(name))
    check("long answer cut to 1200 at a word", len(a[1]["answer"]) <= 1200 and a[1]["answer"].endswith("..."))
    check("digest still unchanged after answers", tb.digest(tl.read(name)) == h0)
    check("a Hermes line not straight after an Ask is not an answer",
          tl.asks({"history": ["Ask: (2026-12-08 10:00) q one", "Note: (2026-12-08 10:01) x",
                               "Hermes: (2026-12-08 10:02) stray"]})[0]["answer"] == "")
    check("todo lists unanswered asks only", ta.todo({"5": tl.read(name)}) == [])
    tl.add_ask(name, "Third?")
    check("todo finds the new ask", ta.todo({"5": tl.read(name)}) == [("5", 3)])
    check("clean drops echoed section tags", ta.clean("<ticket> 1169 </ticket> <docs> </docs> Check the list.") == "1169 Check the list.",
          ta.clean("<ticket> 1169 </ticket> <docs> </docs> Check the list."))
    # clean(): the answer gate
    check("clean strips think, markdown, IPs", ta.clean("<think>x</think>## Steps\n**Run** `ls` on 192.168.1.5 now")
          == "Steps Run ls on [address] now", ta.clean("<think>x</think>## Steps\n**Run** `ls` on 192.168.1.5 now"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
