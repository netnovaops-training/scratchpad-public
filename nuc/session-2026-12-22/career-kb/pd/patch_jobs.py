"""patch_jobs.py (12-22): wires jobs.py + jobs.js/css into Print Dammit, next to My appointments. Backups first."""
import re, shutil
from pathlib import Path
PD = Path.home() / "print-dammit"; BK = Path.home() / "archive-pd/2026-12-22"; BK.mkdir(parents=True, exist_ok=True)
def sub(t, a, b):
    assert t.count(a) == 1, (a[:60], t.count(a)); return t.replace(a, b)
def edit(rel, f):
    p = PD / rel; shutil.copy2(p, BK / (p.name + ".before-jobs")); t = p.read_text(encoding="utf-8"); n = f(t); p.write_text(n, encoding="utf-8")
def app(t):
    assert "jobs.get(" not in t
    a = "        if cal.get(self, path, self.who()):"; t = sub(t, a, "        if jobs.get(self, path, self.who()):   # /api/jobs (12-22)\n            return\n" + a)
    a = '        if path == "/api/appts/added":'
    t = sub(t, a, '''        if path == "/api/jobs/mark":   # My jobs (12-22): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 500))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            jobs.post(self, body if isinstance(body, dict) else {}, email)
            return
''' + a)
    m = re.search(r"^import cal\b.*$|^import .*\bcal\b.*$", t, re.M); assert m, "cal import"
    return t.replace(m[0], m[0] + "\nimport jobs   # My jobs card (12-22)", 1)
edit("app.py", app)
edit("find.py", lambda t: sub(t, '"/appts.js", "/appts.css")', '"/appts.js", "/appts.css", "/jobs.js", "/jobs.css")'))
def ix(t):
    t = sub(t, '<section class="group" id="g-print">', '<section class="group" id="jobs" aria-label="My jobs" hidden><h2>&#128188; My jobs</h2><div class="jbl"></div><button class="chip jbmore" type="button" hidden></button><p class="meta jbsay" role="status" aria-live="polite"></p></section>\n<section class="group" id="g-print">')
    m = re.search(r'<link rel="stylesheet" href="/appts\.css[^>]*>', t); t = t.replace(m[0], m[0] + '\n<link rel="stylesheet" href="/jobs.css?v=jb1222">', 1)
    m = re.search(r'<script src="/appts\.js[^>]*></script>', t); return t.replace(m[0], m[0] + '\n<script src="/jobs.js?v=jb1222"></script>', 1)
edit("static/index.html", ix)
edit("Dockerfile", lambda t: re.sub(r"(COPY [^\n]*\bcal\.py)", r"\1 jobs.py", t, count=1))
assert "jobs.py" in (PD / "Dockerfile").read_text(); print("patched")
