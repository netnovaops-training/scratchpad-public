"""Wire mailq.py (email a scan) into Print Dammit (12-21, G3). Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
app = Path("app.py"); s = app.read_text()
def rep(a, b):
    global s
    if b in s: return
    assert a in s, a[:60]; s = s.replace(a, b, 1)
rep("import visits   # noqa: E402", "import mailq   # noqa: E402  email a scan via the NUC (12-21, G3)\nimport visits   # noqa: E402")
rep('''        if path == "/api/visits" and visits.get(self, path, self.who()):   # follow-ups (12-21)
            return''', '''        if path == "/api/visits" and visits.get(self, path, self.who()):   # follow-ups (12-21)
            return
        if path == "/api/mailq" and mailq.get(self, path, self.who(), sys.modules[__name__]):   # NUC mailer (12-21)
            return''')
rep('''            if scan.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__]):''',
    '''            if mailq.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__]):
                return
            if scan.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__]):''')
rep('''        if path == "/api/visits":   # appointment follow-ups (12-21): CSRF first''', '''        if path == "/api/mailq/done":   # NUC mailer marks a scan email sent (12-21): CSRF first, Jason only inside
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 2000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            mailq.post(self, path, body if isinstance(body, dict) else {}, email, sys.modules[__name__])
            return
        if path == "/api/visits":   # appointment follow-ups (12-21): CSRF first''')
app.write_text(s)
d = Path("Dockerfile"); t = d.read_text()
if "mailq.py" not in t:
    t = t.replace("visits.py /app/", "visits.py mailq.py /app/"); assert "mailq.py" in t; d.write_text(t)
h = Path("static/index.html"); t = h.read_text()
a = '<button class="go" id="scanprint">&#128424; Print a copy</button>'
if "scanmail" not in t:
    assert a in t
    t = t.replace(a, a + '<button class="go" id="scanmail">&#9993; Email it to me</button>', 1)
    js = "$('#scanshare').onclick = async () => {"
    assert js in t
    t = t.replace(js, """$('#scanmail').onclick = async () => {   // 12-21 G3: the NUC sends it to her own address within ~2 min
  const b = $('#scanmail'); b.disabled = true;
  const r = await fetch('/api/scan/email', {method:'POST', headers:{...H,'Content-Type':'application/json'}, body: JSON.stringify({id: SC.id})}).catch(() => null);
  b.textContent = r && r.ok ? '✓ On its way to your email' : 'Did not send. Tap to try again.'; b.disabled = !!(r && r.ok);
};
""" + js, 1)
    t = t.replace("function scanReset(){ SC.id = null;", "function scanReset(){ SC.id = null; const m = $('#scanmail'); if (m) { m.disabled = false; m.innerHTML = '&#9993; Email it to me'; }", 1)
    h.write_text(t)
print("patched")
