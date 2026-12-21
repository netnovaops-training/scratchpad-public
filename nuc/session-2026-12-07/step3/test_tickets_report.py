#!/usr/bin/env python3
"""test_tickets_report.py LIB_DIR - tests for `tickets.py close` -> report data and `tickets.py report` (step 3a).

Runs on a throwaway TICKETS_REPO in /tmp; report_data's OUT_DIR is pointed there too, so the live
tickets/report-data is never touched. gitleaks is stubbed (test_report_data.py runs the real one).
Cases: a clean close writes the JSON; a refused scan, a crash (Docker gone) and a broken tag line all leave the
ticket closed with exit 0 and one warning; `report` exits 1 on a refusal and 0 on success. PASS/FAIL, exit 1 on FAIL.
OUTCOME 2026-12-07: written with the step 3a hook.
"""
import contextlib
import importlib
import io
import os
import pathlib
import sys
import tempfile

tmp = pathlib.Path(tempfile.mkdtemp(prefix="tickets-report-test-"))
os.environ["TICKETS_REPO"] = str(tmp)
sys.path.insert(0, sys.argv[1])
tl = importlib.import_module("tickets_lib")
rd = importlib.import_module("report_data")
tk = importlib.import_module("tickets")
rd.REPO = tmp
rd.OUT_DIR = tmp / "tickets" / "report-data"
fails = 0


def check(label, ok):
    """Print PASS/FAIL for one case and count failures."""
    global fails
    print(("PASS " if ok else "FAIL ") + label)
    fails += 0 if ok else 1


def run(*args):
    """Run tickets.py main() with these args; return (exit code, stderr text)."""
    err = io.StringIO()
    sys.argv = ["tickets.py", *args]
    code = 0
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        try:
            tk.main()
        except SystemExit as e:
            code = e.code or 0
    return code, err.getvalue()


def ticket(title, note=""):
    """A new open ticket, optionally with one History note; returns its name."""
    name = tl.new("P3", "UI", title, area="Test")
    if note:
        tl.note(name, note)
    return name


rd.gitleaks = lambda path: []
a = ticket("Report clean close works", "fixed the badge colour #fix (5m)")
code, err = run("close", a, "tested")
check("clean close: exit 0, no warning", code == 0 and not err)
check("clean close: ticket in closed/", (tl.CLOSED / f"{a}.md").exists())
check("clean close: JSON written", (rd.OUT_DIR / f"{a}.json").exists())

rd.gitleaks = lambda path: ["generic-api-key at JSON line 3"]
b = ticket("Report refused scan close works", "rotated a thing #security")
code, err = run("close", b, "tested")
check("refused scan: close still exit 0 and ticket closed", code == 0 and (tl.CLOSED / f"{b}.md").exists())
check("refused scan: one warning, no JSON", "warning: report data not built" in err
      and not (rd.OUT_DIR / f"{b}.json").exists())
code, err = run("report", b)
check("report command: refusal exits 1", code == 1)


def boom(path):
    """Docker missing."""
    raise FileNotFoundError("docker")


rd.gitleaks = boom
c = ticket("Report crash close works", "looked at logs #troubleshoot")
code, err = run("close", c, "tested")
check("crash: close still exit 0, ticket closed", code == 0 and (tl.CLOSED / f"{c}.md").exists())
check("crash: warning names the error type only", "FileNotFoundError" in err and "docker" not in err.split(":")[-1])

rd.gitleaks = lambda path: []
d = ticket("Report broken tag close works", "two tags here #fix #speed")
code, err = run("close", d, "tested")
check("broken tag line: close still exit 0, warning shown", code == 0 and "warning" in err
      and (tl.CLOSED / f"{d}.md").exists())
code, err = run("report", c)
check("report command: rebuild after the crash exits 0 and writes", code == 0 and (rd.OUT_DIR / f"{c}.json").exists())

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
