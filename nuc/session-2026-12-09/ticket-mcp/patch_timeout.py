"""Patch server.new.py: ticket_write logs and reports a tickets.py timeout (audit 12-09)."""
import pathlib
p = pathlib.Path.home() / "team-mcp" / "server.new.py"
s = p.read_text()
a = '''    r = subprocess.run([sys.executable, str(TICKETS_PY)] + argv, capture_output=True, text=True, timeout=60,
                       env={**os.environ, "TICKETS_REPO": str(HOME / "nuc-homelab")}, stdin=subprocess.DEVNULL)
'''
b = '''    try:
        r = subprocess.run([sys.executable, str(TICKETS_PY)] + argv, capture_output=True, text=True, timeout=60,
                           env={**os.environ, "TICKETS_REPO": str(HOME / "nuc-homelab")}, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        # audit 12-09: a timeout was only logged as "TimeoutExpired" by handle(), without the action or ticket.
        # tickets.py holds ~/.tickets.lock while writing, so a hang is most likely a stuck lock: check, do not retry.
        log({"tool": "ticket_write", "action": action, "ticket": name or None, "rc": "timeout"})
        return f"FAILED: tickets.py took over 60 s ({action} {name}). It may or may not have written; read the ticket before retrying."
'''
assert s.count(a) == 1
p.write_text(s.replace(a, b))
print("patched")
