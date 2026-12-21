

# --- security_scan (DRAFT from /afk 2026-12-09; not deployed) ------------------------------------------------
# Jason 12-09: "So if I have an MCP then code check can interact with ollama and my tickets? And security checks".
# run_code + delegate + todo_read/ticket_write already chain tests -> local model -> ticket note; security had no
# tool. This runs the existing ~/nuc-homelab/bin/ticket_code_scan.py --ticket N (semgrep p/default + OWASP Top 10 on
# the files the ticket names, read from Gitea, never writing to a repo; its own flock stops two scans at once).
# Results land in tickets.db, which the ticket page's Security section reads live (sec_findings.for_ticket).
TICKET_CODE_SCAN = HOME / "nuc-homelab" / "bin" / "ticket_code_scan.py"
SCAN_SLOTS = threading.Semaphore(1)


def security_scan(ticket):
    """Semgrep-scan the files one ticket names, now. ticket: its number (e.g. 1165). Returns the scan summary."""
    if not isinstance(ticket, int) or isinstance(ticket, bool) or not 1 <= ticket <= 99999:
        raise ValueError("ticket is the ticket number, e.g. 1165")
    if not SCAN_SLOTS.acquire(blocking=False):
        return "busy: a security scan is already running from this server"
    try:
        r = subprocess.run([sys.executable, str(TICKET_CODE_SCAN), "--ticket", str(ticket)], capture_output=True,
                           text=True, timeout=900, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        log({"tool": "security_scan", "ticket": ticket, "rc": "timeout"})
        return f"FAILED: the scan of ticket {ticket} took over 15 min"
    finally:
        SCAN_SLOTS.release()
    log({"tool": "security_scan", "ticket": ticket, "rc": r.returncode})
    out = (r.stdout + r.stderr).strip()[-3000:]
    return (f"{'ok' if r.returncode == 0 else 'FAILED rc ' + str(r.returncode)}: {out or '(no output)'}\n"
            f"See the Security section of https://example.com/tickets/t/{ticket}")
