# 12-22: My appointments section: app.py GET/POST hooks for cal.get/cal.post + index.html section, css, js.
p = "/home/user/print-dammit/app.py"
s = open(p, encoding="utf-8").read()
if "cal.get(" not in s:
    a = '        if path == "/api/visits" and visits.get(self, path, self.who()):   # follow-ups (12-21)\n'
    assert s.count(a) == 1
    s = s.replace(a, '        if cal.get(self, path, self.who()):   # /api/appts, one-event .ics (12-22)\n            return\n' + a)
    b = '        if path == "/api/visits":   # appointment follow-ups (12-21): CSRF first\n'
    assert s.count(b) == 1
    s = s.replace(b, '''        if path == "/api/appts/added":   # My appointments "Added" (12-22): CSRF first
            if not self.writable():
                return self.send(403, {"error": "blocked"})
            try:
                body = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 500))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            cal.post(self, body if isinstance(body, dict) else {}, email)
            return
''' + b)
    open(p, "w", encoding="utf-8").write(s)
p = "/home/user/print-dammit/static/index.html"
s = open(p, encoding="utf-8").read()
if 'id="appts"' not in s:
    a = '<section class="group" id="g-print">'
    assert s.count(a) == 1
    s = s.replace(a, '<section class="group" id="appts" aria-label="My appointments" hidden><h2>&#128197; My appointments</h2>'
                     '<div class="apchips" role="group" aria-label="Whose appointments"></div><div class="apl"></div>'
                     '<button class="chip apmore" type="button" hidden></button></section>\n' + a)
    a = '<link rel="stylesheet" href="/find.css'
    assert s.count(a) == 1
    s = s.replace(a, '<link rel="stylesheet" href="/appts.css?v=ap1222">\n' + a)
    a = '<script src="/find.js'
    assert s.count(a) == 1
    s = s.replace(a, '<script src="/appts.js?v=ap1222"></script>\n' + a)
    open(p, "w", encoding="utf-8").write(s)
print("ok")
