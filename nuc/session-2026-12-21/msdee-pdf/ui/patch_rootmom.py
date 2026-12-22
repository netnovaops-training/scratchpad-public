"""12-21 AFK (Jason: "No mom is root. Me and casey have our own"): / = Mom's page, always purple; /jason = red+black;
/casey = pink. /mom removed. Mom's device link lands on /. The Find page keeps the colour of the home page it came from.
Run on msdee in ~/print-dammit after patch_pagecolors.py; idempotent."""
from pathlib import Path
def edit(fn, pairs):
    p = Path(fn); s = p.read_text()
    for a, b in pairs:
        if b in s: continue
        assert a in s, (fn, a[:60]); s = s.replace(a, b, 1)
    p.write_text(s)
edit("find.py", [('if path in ("/jason", "/jason/", "/casey", "/casey/", "/mom", "/mom/"):', 'if path in ("/jason", "/jason/", "/casey", "/casey/"):')])
edit("devices.py", [('home = {"user5@example.com": "/mom", "user1@example.com": "/jason", "zanetta@msdee.local": "/casey"}',
                     'home = {"user1@example.com": "/jason", "zanetta@msdee.local": "/casey"}   # Mom = /')])
OLD = "window.pdPage = {jason:'Jason',casey:'Zanetta',mom:'Mom'}[location.pathname.split('/')[1]];"
HOME = ("window.pdPage = {jason:'Jason',casey:'Zanetta','':'Mom'}[location.pathname.split('/')[1]]; "
        "localStorage.pdPage = window.pdPage;")
FIND = "window.pdPage = localStorage.pdPage || 'Mom';"
edit("static/index.html", [(OLD, HOME)])
edit("static/find.html", [(OLD, FIND)])
print("patched")
# Find page "Home" goes back to the page you came from (applied inline on msdee 12-21)
edit("static/find.html", [('<header><a href="/">⬅ Home</a>', '<header><a href="/" id="homelink">⬅ Home</a><script>homelink.href = {Jason:"/jason",Zanetta:"/casey"}[window.pdPage] || "/";</script>')])
