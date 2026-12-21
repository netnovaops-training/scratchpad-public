"""Adds the read-only tickets view (ticket_guest.py) to todo_api.py. Run in ~/learning-src."""
p = 'todo_api.py'
s = open(p).read()
a = '''try:
    import case_page'''
assert s.count(a) == 1
s = s.replace(a, '''try:
    import ticket_guest           # 2026-12-17: read-only /tickets for people with the tickets grant; broken = owner only
except Exception:
    ticket_guest = None
''' + a, 1)
b = '''    def do_GET(self):
        if not self.allowed():
            return
'''
assert s.count(b) == 1
s = s.replace(b, '''    def do_GET(self):
        who = (self.headers.get("X-Auth-Email") or "").strip().lower()
        if who != ADMIN and ticket_guest and ticket_guest.level(who):
            # 2026-12-17: a granted reader gets the read-only list and ticket view, nothing else (no POST, no
            # /reports, /done, /code, /api). Private (VA, secrets) tickets are never shown. See ticket_guest.py.
            return self.send(*ticket_guest.handle_get(tl, self.path.split("?")[0]), csp=ticket_guest.CSP)
        if not self.allowed():
            return
''', 1)
open(p, 'w').write(s)
print("patched")
