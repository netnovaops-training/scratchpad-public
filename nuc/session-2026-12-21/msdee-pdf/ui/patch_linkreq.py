"""12-21 AFK (Jason): "request new links themselves by requesting an email for Android or PC" + "Every use renews
their cookies". linkreq.py wired in (GET/POST /link before who(); POST /api/mailq/link for the NUC sender); every
reply to a device with a valid link renews its 400-day cookie. Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
def edit(fn, pairs):
    p = Path(fn); s = p.read_text()
    for a, b in pairs:
        if b in s: continue
        assert a in s, (fn, a[:70]); s = s.replace(a, b, 1)
    p.write_text(s)
edit("app.py", [
 ("import mailq   # noqa: E402", "import linkreq   # noqa: E402  ask for your own link by email (12-21)\nimport mailq   # noqa: E402"),
 ("        if devices.front(self, urlparse(self.path).path, NUC):",
  "        if linkreq.front(self, urlparse(self.path).path, NUC, sys.modules[__name__]):   # /link (no sign-in)\n            return\n"
  "        if devices.front(self, urlparse(self.path).path, NUC):"),
 ('''        if bridge.handle_bridge(self, urlparse(self.path).path):   # PC bridge: own address+token check, no front door
            return
        email = self.who()''', '''        if bridge.handle_bridge(self, urlparse(self.path).path):   # PC bridge: own address+token check, no front door
            return
        if linkreq.front(self, urlparse(self.path).path, NUC, sys.modules[__name__]):   # /link form post (no sign-in)
            return
        email = self.who()'''),
 ('''        if path == "/api/mailq/done":   # NUC mailer marks a scan email sent''', '''        if path == "/api/mailq/link":   # NUC mailer: make the asked-for device link now (12-21), Jason only inside
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 500))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            return linkreq.mint(self, body if isinstance(body, dict) else {}, email, sys.modules[__name__])
        if path == "/api/mailq/done":   # NUC mailer marks a scan email sent'''),
 ('''        for k, v in getattr(self, "xh", ()):   # extra headers for this one reply (devices.renew)''',
  '''        if not getattr(self, "xh", None):
            devices.renew(self)   # 12-21 Jason: "Every use renews their cookies" (any reply to a linked device)
        for k, v in getattr(self, "xh", ()):   # extra headers for this one reply (devices.renew)'''),
])
d = Path("Dockerfile"); t = d.read_text()
if "linkreq.py" not in t:
    t = t.replace("devices.py ", "devices.py linkreq.py ", 1); assert "linkreq.py" in t; d.write_text(t)
print("patched")
