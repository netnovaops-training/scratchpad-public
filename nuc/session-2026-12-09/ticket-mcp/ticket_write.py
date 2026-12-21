

# --- ticket_write (2026-12-09, P2-API-ticket-mcp-write-tools-usable-away / 1165) --------------------------------
# Jason 12-08: "manage tickets when away" through this stdio MCP (ssh, no port) from a Remote Control session.
# Jason 12-09 chose all five writes, close included. Each action runs ~/nuc-homelab/bin/tickets.py with an argv
# list (no shell). Positionals go after "--" so text starting with "-" is never read as a flag. No delete, no
# rename: a wrong close is undone with tickets.py reopen. Every call is logged to calls.jsonl (action + ticket
# name only; the text itself is not logged). tickets.py does its own validation (priority, category, status,
# kind) and its error message is returned as-is.
TICKETS_PY = HOME / "nuc-homelab" / "bin" / "tickets.py"
TW_ACTIONS = ("new", "note", "answer", "close", "status")
TW_MAX_TEXT = 2000
TW_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _tw_text(v, what, need=True):
    """One cleaned text argument: str, control characters and newlines made spaces, 1..TW_MAX_TEXT chars."""
    v = TW_CTRL.sub(" ", str(v or "")).replace("\n", " ").strip()
    if need and not v:
        raise ValueError(f"{what} is required")
    if len(v) > TW_MAX_TEXT:
        raise ValueError(f"{what} is over {TW_MAX_TEXT} characters")
    return v


def ticket_write(action, name="", text="", pri="", cat="", title="", n=0, status="", kind=""):
    """Change a ticket through tickets.py. action:
      new    pri (P0-P3), cat (SEC, API, OPS, UI, ...), title          -> prints the new ticket name
      note   name, text, optional kind (ui|feature|security|design|efficiency|problem)
      answer name, n (question number), text
      close  name, text = the evidence (what was checked and how)
      status name, status (Open|Next|In Progress|Blocked), optional text = why
    Returns tickets.py's output (stdout + stderr, last 2000 chars) and its exit code."""
    if action not in TW_ACTIONS:
        raise ValueError(f"action one of {', '.join(TW_ACTIONS)}")
    if action != "new":
        name = str(name or "").strip().removesuffix(".md")
        if not TICKET_NAME.match(name):
            raise ValueError(f"{name!r} is not a ticket name (form: P1-SEC-short-slug)")
    if action == "new":
        if not re.fullmatch(r"P[0-3]", str(pri)) or not re.fullmatch(r"[A-Z]{2,4}", str(cat)):
            raise ValueError("new needs pri P0-P3 and cat such as SEC, API, OPS, UI")
        argv = ["new", "--", pri, cat, _tw_text(title, "title")]
    elif action == "note":
        argv = ["note"] + (["--kind", str(kind)] if kind else []) + ["--", name, _tw_text(text, "text")]
    elif action == "answer":
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 99:
            raise ValueError("answer needs n, the question number (1-99)")
        argv = ["answer", "--", name, str(n), _tw_text(text, "text")]
    elif action == "close":
        argv = ["close", "--", name, _tw_text(text, "evidence (text)")]
    else:
        why = _tw_text(text, "why", need=False)
        argv = ["status", "--", name, _tw_text(status, "status")] + ([why] if why else [])
    r = subprocess.run([sys.executable, str(TICKETS_PY)] + argv, capture_output=True, text=True, timeout=60,
                       env={**os.environ, "TICKETS_REPO": str(HOME / "nuc-homelab")}, stdin=subprocess.DEVNULL)
    log({"tool": "ticket_write", "action": action, "ticket": name or None, "rc": r.returncode})
    out = (r.stdout + r.stderr).strip()[-2000:]
    return f"{'ok' if r.returncode == 0 else 'FAILED rc ' + str(r.returncode)}: {out or '(no output)'}"
