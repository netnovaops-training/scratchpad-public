"""12-21 AFK: Zanetta joins (Jason: same access as Mom and him, pink; Mom purple; Jason red + black), "Send to" any of
the other two, page themed per person, setup steps only for this device's kind. Run on msdee; idempotent."""
from pathlib import Path
import re
Z = "zanetta@msdee.local"   # device-link identity; no mailbox (Jason to give her real address for "Email it to me")
def edit(path, pairs):
    p = Path(path); s = p.read_text()
    for a, b in pairs:
        if b in s: continue
        assert a in s, (path, a[:60]); s = s.replace(a, b, 1)
    p.write_text(s)
edit("app.py", [
    ('"ALLOWED", "user1@example.com,user3@example.com,user5@example.com")', f'"ALLOWED", "user1@example.com,user3@example.com,user5@example.com,{Z}")'),
    ('NAMES = {"user5@example.com": "Mom", "user1@example.com": "Jason", "user3@example.com": "Jason"}',
     f'NAMES = {{"user5@example.com": "Mom", "user1@example.com": "Jason", "user3@example.com": "Jason", "{Z}": "Zanetta"}}'),
])
edit("devices.py", [('WHO = {"mom": "user5@example.com", "jason": "user1@example.com"}',
                     f'WHO = {{"mom": "user5@example.com", "jason": "user1@example.com", "z": "{Z}"}}')])
edit("mailq.py", [('''    if path == "/api/scan/email":
''', f'''    if path == "/api/scan/email" and email.endswith(".local"):   # Zanetta: no mailbox on file yet
        h.send(409, {{"error": "Jason needs your email address first. Use Save or Send instead."}})
        return True
    if path == "/api/scan/email":
''')])
edit("shares.py", [
    ('PEOPLE = {"user5@example.com": "Mom", "user1@example.com": "Jason", "user3@example.com": "Jason"}',
     f'PEOPLE = {{"user5@example.com": "Mom", "user1@example.com": "Jason", "user3@example.com": "Jason", "{Z}": "Zanetta"}}'),
    ('SEND_TO = {"Mom": "user1@example.com", "Jason": "user5@example.com"}   # one household of two',
     f'ADDR = {{"Mom": "user5@example.com", "Jason": "user1@example.com", "Zanetta": "{Z}"}}   # 12-21: three people'),
    ('''    h.send(200, {"me": me, "other": "Jason" if me == "Mom" else "Mom",''',
     '''    dev = __import__("devices").lookup(__import__("devices").cookie_of(h), touch=False) or {}
    h.send(200, {"me": me, "others": [n for n in ADDR if n != me], "other": "Jason" if me == "Mom" else "Mom",
                 "device": "android" if "android" in dev.get("name", "").lower() else "pc" if dev else "",'''),
    ('''    to = SEND_TO.get(PEOPLE.get(email, ""))''',
     '''    me = PEOPLE.get(email, "")
    to = ADDR.get(str(b.get("to") or ("Jason" if me == "Mom" else "Mom")))
    if to in mine(email):
        to = None'''),
])
# page: theme + device-kind steps (applied before paint from the last known values)
HEAD = '''<script>/* 12-21: who + device kind, remembered so the colours don't flash */
document.documentElement.dataset.who = localStorage.pdWho || ""; document.documentElement.dataset.dev = localStorage.pdDev || "";</script>
<style>/* PEOPLE-THEMES-1221: Mom = lavender (default), Zanetta = pink, Jason = red + black */
html[data-who=Zanetta]{--bg:#fff7fa;--card:#ffffff;--ink:#3a2230;--soft:#6d5062;--bolt:#b03a73;--line:#f3d9e6;--btn:#fbe0ec;--btn-edge:#e3a0c1;--field:#ffffff;--lilac:#fdeef5}
html[data-who=Jason]{--bg:#121212;--card:#1c1c1c;--ink:#f2f2f2;--soft:#c4c4c4;--bolt:#ff5a52;--line:#3a3a3a;--btn:#2b1416;--btn-edge:#d93a33;--field:#181818;--lilac:#221517;--ok:#5fd38a;--bad:#ff8a80}
html[data-who=Jason] body{background-image:none}
html[data-dev=android] .only-pc,html[data-dev=pc] .only-android{display:none}
</style>
'''
for f in ("static/index.html", "static/find.html"):
    p = Path(f); s = p.read_text()
    if "PEOPLE-THEMES-1221" not in s:
        s = s.replace("</head>", HEAD + "</head>", 1)
    s = s.replace("<li><b>Android phone:</b>", '<li class="only-android"><b>Android phone:</b>', 1)
    s = s.replace("<li><b>Computer (Chrome or Edge):</b>", '<li class="only-pc"><b>Computer (Chrome or Edge):</b>', 1)
    s = re.sub(r"v=1221[a-z]", "v=1221f", s)
    p.write_text(s)
print("patched")
