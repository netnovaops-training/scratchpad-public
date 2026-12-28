"""12-21 AFK (Jason: /link only sends HIM a request): wire GET /approve/<id> + POST /api/link/approve. Idempotent."""
from pathlib import Path
p = Path("app.py"); s = p.read_text()
pairs = [('''        if path == "/api/mailq/link":   # NUC mailer''', '''        if path == "/api/link/approve":   # Jason OKs someone's link ask (12-21)
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 500))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            return linkreq.approve(self, body if isinstance(body, dict) else {}, email, sys.modules[__name__])
        if path == "/api/mailq/link":   # NUC mailer''')]
for a, b in pairs:
    if b not in s:
        assert a in s; s = s.replace(a, b, 1)
import re
m = re.search(r"\n( +)if find\.get\(self, path, self\.who\(\)\):", s) or re.search(r"\n( +)if find\.get\(self, path, [^)]*\):", s)
assert m, "find.get anchor"
line = "linkreq.get(self, path, self.who(), sys.modules[__name__])"
if line not in s:
    ind = m[1]
    s = s[:m.start()] + f"\n{ind}if path.startswith(\"/approve/\") and {line}:   # 12-21 Jason approves a link ask\n{ind}    return" + s[m.start():]
p.write_text(s); print("patched")
