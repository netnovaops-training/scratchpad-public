#!/usr/bin/env python3
"""test_todo_read.py - tests for team-mcp todo_read after the ticket-system repoint (2026-12-03).

Run: python3 ~/team-mcp/test_todo_read.py [path/to/server.py]  (default ~/team-mcp/server.new.py)
Builds a fake HOME with tickets/, tickets/closed/ and TODO.md in a temp folder, imports the server with that
HOME, and checks: item lookup (open, closed, .md suffix, unknown, bad names, traversal, symlink escape,
long-file cut), now block, search, and the empty call. Stdlib only; never touches the real ~/nuc-homelab.
"""
import importlib.util
import os
import pathlib
import sys
import tempfile

SERVER = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path.home() / "team-mcp" / "server.new.py")
fails = 0


def check(name, cond):
    """Print one PASS/FAIL line and count failures."""
    global fails
    print(("PASS " if cond else "FAIL ") + name)
    fails += 0 if cond else 1


with tempfile.TemporaryDirectory() as home:
    h = pathlib.Path(home)
    t = h / "nuc-homelab" / "tickets"
    (t / "closed").mkdir(parents=True)
    (t / "P2-API-open-one.md").write_text("# P2-API-open-one\n- **Status:** Open\n", encoding="utf-8")
    (t / "closed" / "P1-SEC-done-one.md").write_text("# P1-SEC-done-one\n", encoding="utf-8")
    (t / "P3-DOC-long-one.md").write_text("x" * 70_000 + "NEWEST", encoding="utf-8")
    (h / "secret.txt").write_text("SECRET", encoding="utf-8")
    os.symlink(h / "secret.txt", t / "P2-SEC-link-out.md")
    (h / "nuc-homelab" / "TODO.md").write_text(
        "# Tracker\n\n## Now (Next and In Progress)\n\n- [ ] [P2-API-open-one](tickets/P2-API-open-one.md) Open one\n"
        "\n## P1 High (1)\n\n- [ ] [P1-SEC-other](tickets/P1-SEC-other.md) Other thing\n", encoding="utf-8")
    os.environ["HOME"] = home
    spec = importlib.util.spec_from_file_location("srv", SERVER)
    srv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(srv)
    tr = srv.todo_read
    check("open ticket", tr(item="P2-API-open-one").startswith("# P2-API-open-one"))
    check(".md suffix ok", tr(item="P2-API-open-one.md").startswith("# P2-API-open-one"))
    check("closed ticket tagged", tr(item="P1-SEC-done-one").startswith("[closed] # P1-SEC-done-one"))
    check("unknown", "not found" in tr(item="P2-API-nope"))
    check("traversal refused", "not a ticket name" in tr(item="../secrets.refs"))
    check("slash refused", "not a ticket name" in tr(item="P2-API-a/../../x"))
    check("lowercase prefix refused", "not a ticket name" in tr(item="p2-api-open-one"))
    check("symlink escape refused", "refused" in tr(item="P2-SEC-link-out") and "SECRET" not in tr(item="P2-SEC-link-out"))
    long = tr(item="P3-DOC-long-one")
    check("long cut keeps end", long.endswith("NEWEST") and long.startswith("[... start cut"))
    now = tr(now=True)
    check("now block", "P2-API-open-one" in now and "P1-SEC-other" not in now)
    check("search", "P1-SEC-other" in tr(search="other thing"))
    check("search no match", tr(search="zzz") == "no match")
    check("empty call", "give item" in tr())

print(f"{'ALL PASS' if not fails else str(fails) + ' FAIL'}")
sys.exit(1 if fails else 0)
