"""Wire devices.py (device links, no SSO) into Print Dammit (12-21 AFK). Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
app = Path("app.py"); s = app.read_text()
def rep(a, b):
    global s
    if b in s: return
    assert a in s, a[:70]; s = s.replace(a, b, 1)
rep("import shares   # noqa: E402", "import devices   # noqa: E402  device links instead of SSO (12-21)\nimport shares   # noqa: E402")
rep('''    def do_GET(self):
        """Page, static files, state, one stored file."""
        if not self.who():''', '''    def do_GET(self):
        """Page, static files, state, one stored file."""
        if devices.front(self, urlparse(self.path).path, NUC):   # /d/<link>, /api/device/verify, per-device manifest
            return
        if not self.who():''')
rep('''        if path in ("/", "/index.html"):
            return self.static("index.html")''', '''        if path in ("/", "/index.html"):
            devices.renew(self)   # keep this device's 400-day cookie fresh
            return self.static("index.html")''')
rep('''        if path == "/api/share/inbox" and shares.get(''', '''        if path == "/api/devices" and devices.api(self, path, self.who()):   # Devices card, Jason only (12-21)
            return
        if path == "/api/share/inbox" and shares.get(''')
rep('''        if path in ("/api/share/send", "/api/share/seen"):''', '''        if path == "/api/devices":   # make / switch off a device link (12-21): CSRF first, Jason only inside
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 1000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            devices.api(self, path, email, body if isinstance(body, dict) else {})
            return
        if path in ("/api/share/send", "/api/share/seen"):''')
rep('''        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")''', '''        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in getattr(self, "xh", ()):   # extra headers for this one reply (devices.renew)
            self.send_header(k, v)''')
app.write_text(s)
d = Path("Dockerfile"); t = d.read_text()
if "devices.py" not in t:
    t = t.replace("shares.py /app/", "shares.py devices.py /app/"); assert "devices.py" in t; d.write_text(t)
print("patched")
