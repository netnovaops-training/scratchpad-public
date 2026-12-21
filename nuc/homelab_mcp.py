#!/usr/bin/env python3
"""homelab_mcp.py - one MCP server for the homelab: the ticket list, a ticket's code notes, and what runs.

HOW IT IS REACHED: Claude Code (or Hermes) on the PC runs `ssh server@100.64.0.10 ~/bin/homelab-mcp-stdio`,
the same way as actual-mcp-stdio. MCP travels over stdin/stdout, so no port is opened (rule: no new open
ports) and nothing new faces the network. Standard library only: no pip, no SDK, nothing to audit.

TOOLS (read-only unless started with --write):
  ticket_find(query)          open tickets whose name, title or fields contain every word
  ticket_next(area, limit)    what to work on: In Progress, then Next, then Open (never Blocked), like `tickets.py next`
  ticket_show(name)           one ticket in full, with its todo-code/<NAME>.md notes if they exist
  ticket_questions()          open tickets with unanswered "Questions for Jason"
  services()                  containers on this machine with their status and home.route / home.docs labels
  backup_status()             one line per backup copy in ~/nuc-homelab/replication.toml (added 2026-12-02)
  ticket_new(pri, cat, title) --write only: create a ticket (tickets_lib.new)
  ticket_note(name, text)     --write only: add a dated Review line to the History (tickets_lib.note)
  ticket_status(name, status) --write only: Open / Next / In Progress / Blocked (tickets_lib.set_status)
  ticket_close(name, evidence) --write only: Verified + DONE-LOG line (tickets_lib.close); evidence required
Every write goes through ~/nuc-homelab/bin/tickets_lib.py: the same lock (~/.tickets.lock), temp file + rename and
TODO.md rebuild as the CLI and the /todo page, so the page shows a change at once. Nothing here commits to git;
the session that writes commits ~/nuc-homelab after its batch, as with the CLI.

PROTOCOL: newline-delimited JSON-RPC 2.0 as in the MCP stdio transport: initialize, notifications (no reply),
ping, tools/list, tools/call. Tool failures (incl. TicketError) come back as isError results; unknown methods
as -32601, unknown or not-enabled tools as -32602.

HISTORY / OUTCOMES:
- 2026-11-16 suggested (P2-NET-mcp-server-homelab-over-ssh-stdlib), installed 2026-11-21 by the autopilot with
  todo_find / todo_next / todo_item / todo_add / todo_tick over ~/nuc-homelab/TODO-ALL.md via todo_api.py.
- 2026-12-01 the list moved to one file per ticket (tickets_lib.py) and TODO-ALL.md was retired. The old server
  then could not answer at all: todo_api.read_list() reads the missing file. Found 2026-12-06 by the autopilot
  (ticket P2-API-missing-mcp-server-list); this version replaces every todo_* tool with a ticket_* tool backed by
  tickets_lib, so there is still no second parser. Old copy: ~/archive/2026-12-06/learning-src/homelab_mcp.py.
- todo_tick's bool lesson is kept: ticket_status takes only the four status words, and closing is its own tool
  that refuses empty evidence (tickets_lib.close), so a stray "false" can never close a ticket.
- Tests: ~/learning-src/test_homelab_mcp.sh (read-only against the live list: md5 of tickets/ unchanged; write
  tools run against a copy under TICKETS_REPO, never the live list).
NOT registered in Claude Code yet: `claude mcp add homelab -- ssh server@100.64.0.10 /home/user/bin/homelab-mcp-stdio`
is Jason's step on the PC (it changes his Claude config). Add --write to that line only if he wants writes.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "nuc-homelab" / "bin"))
import tickets_lib as L  # noqa: E402  (the ticket files' own parser, lock and writers)

WRITE = "--write" in sys.argv
ORDER = {"In Progress": 0, "Next": 1, "Open": 2}  # same order as tickets_lib.next_ticket; Blocked is never offered
CODE_DIR = L.REPO / "todo-code"


def brief(t):
    """One line per ticket: name [status] [effort] title  (area)."""
    f = t["fields"]
    effort = (f.get("Effort / Need / Difficulty", "") or "?").split(" / ")[0]
    return f'{t["name"]} [{f.get("Status", "?")}][{effort}] {f.get("Title", "")}  ({f.get("Area", "")})'


def ticket_find(query, limit=25):
    """Open tickets where every word of query appears in the name or any field (case-insensitive)."""
    words = (query or "").lower().split()
    if not words:
        return "A search word is needed."
    out = [brief(t) for t in L.all_tickets()
           if all(w in (t["name"] + " " + " ".join(t["fields"].values())).lower() for w in words)]
    limit = max(1, min(int(limit or 25), 100))
    if not out:
        return "Nothing matches."
    return "\n".join(out[:limit]) + (f"\n... {len(out) - limit} more" if len(out) > limit else "")


def ticket_next(area="", limit=5, skip_waiting=True):
    """Best tickets to work on, best first: In Progress, then Next, then Open, then by name (P0 before P3).

    area: optional text that must appear in the ticket's Area or Title (e.g. "abyss", "MCP").
    skip_waiting: leave out tickets listed in ~/nuc-homelab/autopilot-skip.txt ("waiting on Jason"), as the
    autopilot does with `tickets.py next --skip`. Blocked tickets are never listed.
    """
    try:
        limit = max(1, min(int(limit or 5), 25))
    except (TypeError, ValueError):
        return "limit must be a whole number."
    skip = L.read_skip(L.REPO / "autopilot-skip.txt") if skip_waiting else set()
    a = (area or "").lower()
    rows = [t for t in L.all_tickets() if t["fields"].get("Status") in ORDER and t["name"] not in skip
            and a in (t["fields"].get("Area", "") + " " + t["fields"].get("Title", "")).lower()]
    rows.sort(key=lambda t: (ORDER[t["fields"]["Status"]], t["name"]))
    return "\n".join(brief(t) for t in rows[:limit]) or "No open tickets there."


def ticket_show(name):
    """The whole ticket file (open or closed) plus its todo-code/<NAME>.md notes, cut at 15000 characters."""
    t = L.read((name or "").strip())
    out = t["text"]
    f = CODE_DIR / f'{t["name"]}.md'
    if f.is_file():
        out += "\n\n----- code notes (todo-code) -----\n" + f.read_text(encoding="utf-8")[:15000]
    return out


def ticket_questions():
    """Open tickets that still have unanswered questions for Jason, P0/P1 first."""
    rows = L.questions()
    return "\n".join(f'{r["id"]}: {r["title"]}\n' + "\n".join(f"  Q: {q}" for q in r["asks"]) for r in rows) \
        or "No open questions."


def services():
    """docker ps -a on the NUC: name, status and the home.route / home.docs labels (read-only)."""
    fmt = '{{.Names}}\t{{.Status}}\t{{.Label "home.route"}}\t{{.Label "home.docs"}}'
    r = subprocess.run(["docker", "ps", "-a", "--format", fmt], capture_output=True, text=True, timeout=20)
    return r.stdout.strip() or ("docker said: " + r.stderr.strip()[:300])


def backup_status():
    """One OK/OLD/MISSING/FAILED/NONE line per backup copy in ~/nuc-homelab/replication.toml, then a fault count.

    Added 2026-12-02 (autopilot, ticket P2-API-backup-status-old-copy-map-line). Runs backup_status.py as its own
    process so a bad map or a slow git call cannot take the MCP server down; it is read-only (file times, last
    log line, newest commit) and needs no password. Exit 1 there only means "some copy needs a look", not an error.
    """
    r = subprocess.run([sys.executable, str(Path.home() / "learning-src/backup_status.py")],
                       capture_output=True, text=True, timeout=60)
    return r.stdout.strip() or ("backup_status said: " + r.stderr.strip()[-300:])


def ticket_new(pri, cat, title, issue="", acceptance="", env=""):
    """Create an Open ticket in the Inbox area; returns its name. TicketError on a bad priority/category/title."""
    return "Created " + L.new(pri, cat, title, env=env, issue=issue, acceptance=acceptance)


def ticket_note(name, text):
    """Append 'Review: (date) text' to the ticket's History."""
    L.note((name or "").strip(), text or "")
    return "OK"


def ticket_status(name, status, why=""):
    """Set Open / Next / In Progress / Blocked. Verified is refused here (tickets_lib): use ticket_close."""
    L.set_status((name or "").strip(), status, why or "")
    return "OK"


def ticket_close(name, evidence):
    """Close as Verified after the ticket's Verification Gate passed; empty evidence is refused by tickets_lib."""
    L.close((name or "").strip(), evidence or "")
    return "Closed"


def schema(props=None, required=()):
    """A JSON Schema object for a tool's arguments."""
    return {"type": "object", "properties": props or {}, "required": list(required)}


S, I, B = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
TOOLS = {  # name: (function, description, input schema, writes?)
    "ticket_find": (ticket_find, "Search open tickets; every word must match the name or a field.",
                    schema({"query": S, "limit": I}, ["query"]), False),
    "ticket_next": (ticket_next, "Tickets to work on next, best first (In Progress, Next, Open; never Blocked). "
                    "Optional area text; skip_waiting (default true) leaves out tickets waiting on Jason.",
                    schema({"area": S, "limit": I, "skip_waiting": B}), False),
    "ticket_show": (ticket_show, "One ticket in full (fields, questions, history) and its code notes.",
                    schema({"name": S}, ["name"]), False),
    "ticket_questions": (ticket_questions, "Open tickets with unanswered questions for Jason.", schema(), False),
    "services": (services, "Containers on the NUC with status and home.* labels.", schema(), False),
    "backup_status": (backup_status, "How old every backup copy is: one OK/OLD/MISSING/FAILED/NONE line per copy "
                      "in the replication map.", schema(), False),
    "ticket_new": (ticket_new, "Create a ticket (write). pri P0-P3, cat SEC|DB|API|OPS|UI|NET|BAK|DOC.",
                   schema({"pri": S, "cat": S, "title": S, "issue": S, "acceptance": S, "env": S},
                          ["pri", "cat", "title"]), True),
    "ticket_note": (ticket_note, "Add a dated Review line to a ticket's History (write).",
                    schema({"name": S, "text": S}, ["name", "text"]), True),
    "ticket_status": (ticket_status, "Set a ticket's status to Open, Next, In Progress or Blocked (write).",
                      schema({"name": S, "status": {"type": "string", "enum": ["Open", "Next", "In Progress", "Blocked"]},
                              "why": S}, ["name", "status"]), True),
    "ticket_close": (ticket_close, "Close a ticket as Verified, only after its Verification Gate passed (write). "
                     "evidence = what was tested and what it showed.",
                     schema({"name": S, "evidence": S}, ["name", "evidence"]), True),
}


def handle(msg):
    """Result for one request; raises KeyError for an unknown method, LookupError for an unknown tool."""
    method, params = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "homelab", "version": "0.2"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [{"name": n, "description": d, "inputSchema": sc}
                          for n, (f, d, sc, w) in TOOLS.items() if WRITE or not w]}
    if method == "tools/call":
        name = params.get("name")
        if name not in TOOLS or (TOOLS[name][3] and not WRITE):
            raise LookupError(name)
        try:
            text, err = TOOLS[name][0](**(params.get("arguments") or {})), False
        except Exception as e:  # a tool failure is a result the model can read, not a protocol error
            text, err = f"error: {type(e).__name__}: {e}", True
        return {"content": [{"type": "text", "text": str(text)}], "isError": err}
    raise KeyError(method)


def send(obj):
    """Write one JSON-RPC message as a single line and flush (the stdio transport is line-framed)."""
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def main():
    """Serve requests from stdin until it closes; notifications get no reply, bad JSON gets -32700."""
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
            continue
        if "id" not in msg:  # a notification (e.g. notifications/initialized): never answered
            continue
        try:
            send({"jsonrpc": "2.0", "id": msg["id"], "result": handle(msg)})
        except KeyError as e:
            send({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": f"method not found: {e}"}})
        except LookupError as e:
            send({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32602, "message": f"unknown tool: {e}"}})


if __name__ == "__main__":
    main()
