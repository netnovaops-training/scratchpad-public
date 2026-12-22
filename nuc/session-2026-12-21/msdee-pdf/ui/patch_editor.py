"""Wire editor.py (Fix the words) into Print Dammit (12-21 AFK, G4). Run on msdee; idempotent."""
from pathlib import Path
app = Path("app.py"); s = app.read_text()
def rep(a, b):
    global s
    if b in s: return
    assert a in s, a[:70]; s = s.replace(a, b, 1)
rep("import devices   # noqa: E402", "import editor   # noqa: E402  Fix the words (12-21, G4)\nimport devices   # noqa: E402")
rep('''        if find.get(self, path, self.who()):   # /find, /api/find, /api/paper/..., folders per person (12-21)
            return''', '''        if find.get(self, path, self.who()):   # /find, /api/find, /api/paper/..., folders per person (12-21)
            return
        if editor.get(self, path, self.who()):   # /api/paper/<id>/text (12-21)
            return''')
rep('''        if path.startswith(("/api/find/", "/api/paper/")):   # Find my papers writes (12-21): CSRF checked first''',
    '''        if path.startswith("/api/paper/") and path.endswith("/edit"):   # Fix the words (12-21): CSRF, bigger body
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 400_000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            if editor.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__]):
                return
            return self.send(404, {"error": "not found"})
        if path.startswith(("/api/find/", "/api/paper/")):   # Find my papers writes (12-21): CSRF checked first''')
app.write_text(s)
d = Path("Dockerfile"); t = d.read_text()
if "editor.py" not in t:
    t = t.replace("devices.py /app/", "devices.py editor.py /app/"); assert "editor.py" in t; d.write_text(t)
print("patched")
