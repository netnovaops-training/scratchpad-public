"""Wire bridge.py into Print Dammit (12-21, ticket 1419). Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
app = Path("app.py"); s = app.read_text()
def rep(a, b):
    global s
    if b in s: return
    assert a in s, a[:60]; s = s.replace(a, b, 1)
rep("import find   # noqa: E402", "import bridge   # noqa: E402  Ask about my papers + Hermes Agent pull bridge (12-21, ticket 1419)\nimport find   # noqa: E402")
rep('''    def do_POST(self):
        """Print or delete one queued item. JSON body {id, range?, copies?}."""
        email = self.who()''', '''    def do_POST(self):
        """Print or delete one queued item. JSON body {id, range?, copies?}."""
        if bridge.handle_bridge(self, urlparse(self.path).path):   # PC bridge: own address+token check, no front door
            return
        email = self.who()''')
rep('''        if printer_admin.get(self, path, self.who()):   # /api/printer/fw, Jason only (12-21)
            return''', '''        if printer_admin.get(self, path, self.who()):   # /api/printer/fw, Jason only (12-21)
            return
        if bridge.get(self, path, self.who()):   # /api/ask/<id> (12-21)
            return''')
rep('''        if path.startswith("/api/scan"):   # Scan a paper (12-21): CSRF checked first''', '''        if path == "/api/ask":   # Ask about my papers (12-21): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            bridge.post(self, path, body if isinstance(body, dict) else {}, email)
            return
        if path.startswith("/api/scan"):   # Scan a paper (12-21): CSRF checked first''')
app.write_text(s)
d = Path("Dockerfile"); t = d.read_text()
if "bridge.py" not in t:
    t = t.replace("printer_admin.py /app/", "printer_admin.py bridge.py /app/"); assert "bridge.py" in t; d.write_text(t)
cm = Path("compose.yml"); t = cm.read_text()
line = "      - ./printer-admin.secret:/run/secrets/printer-admin:ro"
add = line + "\n      - ./bridge.token:/run/secrets/bridge.token:ro   # Hermes bridge token (copy of Pass \"Print Dammit bridge token\"), 12-21"
if "bridge.token" not in t:
    assert line in t; cm.write_text(t.replace(line, add, 1))
print("patched")
