"""patch_find.py (2026-12-21, ticket 1413): wire find.py into Print Dammit's app.py (copy-test-swap by hand:
run on a copy, py_compile, then swap). Idempotent: refuses if already patched."""
import sys
p = sys.argv[1]
s = open(p).read()
assert "import find" not in s, "already patched"
s = s.replace("import career   # noqa: E402  Mom's skills bank (career helper step 1, 12-03)\n",
              "import career   # noqa: E402  Mom's skills bank (career helper step 1, 12-03)\n"
              "import find   # noqa: E402  Find my papers: search, page pictures, viewer, print (12-21, ticket 1413)\n", 1)
a = '''        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self.static("index.html")'''
assert s.count(a) == 1
s = s.replace(a, '''        path = urlparse(self.path).path
        if find.get(self, path):   # /find, /api/find, /api/paper/... (12-21)
            return
        if path in ("/", "/index.html"):
            return self.static("index.html")''')
b = '''        if path == "/api/text" and self.writable():
            return self.text_or_link(email)'''
assert s.count(b) == 1
s = s.replace(b, '''        if path.startswith(("/api/find/", "/api/paper/")):   # Find my papers writes (12-21): CSRF checked first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 8000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            if find.post(self, path, body if isinstance(body, dict) else {}, PRN, email):
                return
            return self.send(404, {"error": "not found"})
''' + b)
c = '''types = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".png": "image/png",'''
assert s.count(c) == 1
s = s.replace(c, '''types = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".png": "image/png",
                 ".css": "text/css",''')
open(p, "w").write(s)
print("patched")
