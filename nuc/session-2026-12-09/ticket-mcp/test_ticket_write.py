#!/usr/bin/env python3
"""test_ticket_write.py - tests for team-mcp ticket_write (2026-12-09, ticket 1165).

Run: python3 ~/team-mcp/test_ticket_write.py [path/to/server.py]  (default ~/team-mcp/server.new.py)
Copies ~/nuc-homelab/tickets, TODO.md and DONE-LOG.md into a temp HOME (bin/ is a symlink to the real tickets.py),
imports the server with that HOME, and runs every action plus the refusals: bad names, traversal, flag-looking
text, bad n, empty text, over-long text, unknown action. Checks the real ~/nuc-homelab is untouched. Stdlib only.
"""
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import sys
import tempfile

REAL = pathlib.Path.home() / "nuc-homelab"
SERVER = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path.home() / "team-mcp" / "server.new.py")
fails = 0


def check(name, cond, extra=""):
    """Print one PASS/FAIL line and count failures."""
    global fails
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if not cond and extra else ""))
    fails += 0 if cond else 1


def digest(p):
    """sha256 of TODO.md + every ticket file name, to prove the real repo did not change."""
    h = hashlib.sha256((p / "TODO.md").read_bytes())
    for f in sorted((p / "tickets").rglob("*.md")):
        h.update(f.name.encode())
    return h.hexdigest()


before = digest(REAL)
with tempfile.TemporaryDirectory() as home:
    h = pathlib.Path(home)
    nh = h / "nuc-homelab"
    nh.mkdir()
    shutil.copytree(REAL / "tickets", nh / "tickets")
    for f in ("TODO.md", "DONE-LOG.md"):
        shutil.copy2(REAL / f, nh / f)
    os.symlink(REAL / "bin", nh / "bin")
    (h / "team-mcp").mkdir()
    os.environ["HOME"] = home
    spec = importlib.util.spec_from_file_location("srv", SERVER)
    srv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(srv)
    W = srv.ticket_write

    r = W("new", pri="P3", cat="OPS", title="Test ticket from ticket_write")
    check("new ok", r.startswith("ok"), r)
    made = sorted((nh / "tickets").glob("P3-OPS-test-ticket*.md"))
    check("new file made", len(made) == 1)
    name = made[0].stem if made else "P3-OPS-none"
    r = W("note", name=name, text="-rf looks like a flag but is text")
    check("note ok, dash text kept", r.startswith("ok") and "-rf looks like a flag" in made[0].read_text(), r)
    r = W("note", name=name, text="scope", kind="feature")
    check("note with kind", r.startswith("ok"), r)
    r = W("note", name=name, text="x", kind="nonsense")
    check("bad kind refused by tickets.py", r.startswith("FAILED"), r)
    r = W("status", name=name, status="Next", text="testing")
    check("status Next", r.startswith("ok") and "**Status:** Next" in made[0].read_text(), r)
    r = W("status", name=name, status="Verified")
    check("status Verified refused", r.startswith("FAILED"), r)
    r = W("answer", name=name, n=1, text="an answer")
    check("answer runs (no question 1 -> tickets.py says so)", r.startswith(("ok", "FAILED")), r)
    r = W("close", name=f"{name}.md", text="closed by test_ticket_write")
    check("close ok (.md suffix allowed)", r.startswith("ok") and (nh / "tickets" / "closed" / f"{name}.md").is_file(), r)
    for bad in ("../../etc/passwd", "P2-API-x/../../y", "--help", "P9-API-x", ""):
        try:
            W("note", name=bad, text="x")
            check(f"bad name refused: {bad!r}", False)
        except ValueError:
            check(f"bad name refused: {bad!r}", True)
    for args, what in ((dict(action="answer", name=name, n="1", text="x"), "n as string"),
                       (dict(action="answer", name=name, n=0, text="x"), "n 0"),
                       (dict(action="note", name=name, text="   "), "empty text"),
                       (dict(action="note", name=name, text="x" * 2001), "text too long"),
                       (dict(action="close", name=name, text=""), "close without evidence"),
                       (dict(action="new", pri="P5", cat="OPS", title="x"), "bad pri"),
                       (dict(action="new", pri="P2", cat="ops; rm", title="x"), "bad cat"),
                       (dict(action="delete", name=name), "unknown action")):
        try:
            W(**args)
            check(f"refused: {what}", False)
        except ValueError:
            check(f"refused: {what}", True)
    logs = [json.loads(x) for x in (h / "team-mcp" / "calls.jsonl").read_text().splitlines()]
    check("calls logged without text", logs and all("text" not in e for e in logs) and logs[-1]["tool"] == "ticket_write")
    check("tool listed", "ticket_write" in srv.TOOLS)
check("real ~/nuc-homelab untouched", digest(REAL) == before)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
