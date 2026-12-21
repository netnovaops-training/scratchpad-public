#!/usr/bin/env python3
"""test_next_skip.py - tests for tickets_lib.read_skip / next_ticket(skip) on a throwaway repo (never the live one).

Usage: python3 test_next_skip.py LIB_DIR   (LIB_DIR holds the tickets_lib.py under test)
Builds a temp TICKETS_REPO with four tickets, then checks the pick order with and without a skip file.
"""
import importlib
import os
import pathlib
import sys
import tempfile

tmp = pathlib.Path(tempfile.mkdtemp(prefix="tickets-skip-test-"))
os.environ["TICKETS_REPO"] = str(tmp)
sys.path.insert(0, sys.argv[1])
tl = importlib.import_module("tickets_lib")
(tmp / "tickets").mkdir()


def make(name, status):
    """Write a minimal ticket file with the given status."""
    (tmp / "tickets" / f"{name}.md").write_text(
        f"# {name}\n\n- **Status:** {status}\n- **Title:** t {name}\n\n## History\n\n- Created: 2026-12-05\n",
        encoding="utf-8")


make("P1-SEC-aaa-in-progress", "In Progress")
make("P1-OPS-bbb-open", "Open")
make("P2-API-ccc-open", "Open")
make("P1-NET-ddd-blocked", "Blocked")
skipf = tmp / "skip.txt"
skipf.write_text("# comment\n\nP1-SEC-aaa-in-progress waiting on Jason: x\nP1-OPS-bbb-open waiting on Jason: y\n",
                 encoding="utf-8")

fails = 0


def check(label, got, want):
    """Print PASS/FAIL for one case and count failures."""
    global fails
    ok = got == want
    fails += not ok
    print(("PASS" if ok else "FAIL"), label, "got", got, "want", want)


check("no skip -> in progress first", tl.next_ticket()["name"], "P1-SEC-aaa-in-progress")
check("read_skip names", tl.read_skip(skipf), {"P1-SEC-aaa-in-progress", "P1-OPS-bbb-open"})
check("skip -> next open, blocked never", tl.next_ticket(tl.read_skip(skipf))["name"], "P2-API-ccc-open")
check("missing skip file -> empty", tl.read_skip(tmp / "nope.txt"), set())
check("all skipped -> None",
      tl.next_ticket({"P1-SEC-aaa-in-progress", "P1-OPS-bbb-open", "P2-API-ccc-open"}), None)
print(f"{5 - fails}/5 passed")
sys.exit(1 if fails else 0)
