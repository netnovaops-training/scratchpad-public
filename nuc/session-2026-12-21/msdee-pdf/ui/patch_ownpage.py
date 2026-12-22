"""12-21 Jason: "clicking on the notifications went to my mom's page ... I want everybody to go to their own page"
(+ "I do want my color theme back"). Notifications and links open "/", which is Mom's page. Now each home page
belongs to one person: anyone else opening it is sent (302, query kept) to their own: Mom /, Jason /jason, Zanetta /casey."""
from pathlib import Path
OWN = '''

def own_page(h, path, email, app):
    """Send someone who opened another person's home page to their own (query string kept). True if redirected."""
    own = {"Mom": "/", "Jason": "/jason", "Zanetta": "/casey"}.get(app.NAMES.get(email, ""), "/")
    if path.rstrip("/") == own.rstrip("/"):
        return False
    q = urlparse(h.path).query
    h.send_response(302); h.send_header("Location", own + ("?" + q if q else "")); h.send_header("Content-Length", "0")
    h.send_header("Cache-Control", "no-store"); h.end_headers()
    return True
'''
p = Path("app.py"); s = p.read_text()
a = '''        if path in ("/", "/index.html"):
            devices.renew(self)   # keep this device's 400-day cookie fresh'''
assert s.count(a) == 1
s = s.replace(a, '''        if path in ("/", "/index.html", "/jason", "/jason/", "/casey", "/casey/") and own_page(self, path if path != "/index.html" else "/", self.who(), sys.modules[__name__]):
            return   # 12-21: everyone lands on their own page (notifications open "/")
''' + a)
i = s.index("\nclass ")
s = s[:i] + OWN + s[i:]
p.write_text(s); print("ok")
