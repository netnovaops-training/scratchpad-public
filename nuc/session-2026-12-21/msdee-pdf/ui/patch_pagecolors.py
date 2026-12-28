"""12-21 AFK (Jason: "That red and black is for /Jason only. The purple is for /mom and the pink is for /casey"):
colours follow the page address, not who is signed in. /mom is a real address now; each device link lands on its
owner's page (Mom -> /mom, Jason -> /jason, Zanetta -> /casey). Plain / keeps the signed-in person's own colour.
Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
import re
def edit(fn, pairs):
    p = Path(fn); s = p.read_text()
    for a, b in pairs:
        if b in s: continue
        assert a in s, (fn, a[:60]); s = s.replace(a, b, 1)
    p.write_text(s)
edit("find.py", [('if path in ("/jason", "/jason/", "/casey", "/casey/"):', 'if path in ("/jason", "/jason/", "/casey", "/casey/", "/mom", "/mom/"):')])
edit("devices.py", [('''        h.send_header("Location", "/")
        h.send_header("Cache-Control", "no-store")
        h.send_header("Referrer-Policy", "no-referrer")''', '''        home = {"user5@example.com": "/mom", "user1@example.com": "/jason", "zanetta@msdee.local": "/casey"}
        h.send_header("Location", home.get(lookup(m[1], touch=False).get("who", ""), "/"))   # own page = own colours
        h.send_header("Cache-Control", "no-store")
        h.send_header("Referrer-Policy", "no-referrer")''')])
PAGE = "{jason:'Jason',casey:'Zanetta',mom:'Mom'}[location.pathname.split('/')[1]]"
for fn in ("static/index.html", "static/find.html"):
    edit(fn, [('document.documentElement.dataset.who = localStorage.pdWho || "";',
               f'window.pdPage = {PAGE}; document.documentElement.dataset.who = window.pdPage || localStorage.pdWho || "";   /* colour = page address */')])
edit("static/find.js", [('if (who.me) { localStorage.pdWho = document.documentElement.dataset.who = who.me; }',
                         'if (who.me) { localStorage.pdWho = who.me; if (!window.pdPage) document.documentElement.dataset.who = who.me; }')])
print("patched")
