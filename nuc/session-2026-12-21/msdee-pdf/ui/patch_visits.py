"""Wire visits.py into Print Dammit (12-21, appointment follow-ups). Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
app = Path("app.py"); s = app.read_text()
def rep(a, b):
    global s
    if b in s: return
    assert a in s, a[:60]; s = s.replace(a, b, 1)
rep("import bridge   # noqa: E402", "import visits   # noqa: E402  appointment follow-ups, stars (12-21)\nimport bridge   # noqa: E402")
rep('''        if bridge.get(self, path, self.who()):   # /api/ask/<id> (12-21)
            return''', '''        if bridge.get(self, path, self.who()):   # /api/ask/<id> (12-21)
            return
        if path == "/api/visits" and visits.get(self, path, self.who()):   # follow-ups (12-21)
            return''')
rep('''        if path == "/api/ask":   # Ask about my papers (12-21): CSRF first''', '''        if path == "/api/visits":   # appointment follow-ups (12-21): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            visits.post(self, path, body if isinstance(body, dict) else {}, email)
            return
        if path == "/api/ask":   # Ask about my papers (12-21): CSRF first''')
app.write_text(s)
d = Path("Dockerfile"); t = d.read_text()
if "visits.py" not in t:
    t = t.replace("bridge.py /app/", "bridge.py visits.py /app/"); assert "visits.py" in t; d.write_text(t)
print("patched")
