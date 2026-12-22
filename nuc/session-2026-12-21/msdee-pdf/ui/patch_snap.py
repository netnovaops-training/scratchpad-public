"""12-21 AFK: guided photo of a paper (static/snap.js, served like find.js). Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
import re
V = "v=1221q"
def edit(fn, pairs):
    p = Path(fn); s = p.read_text()
    for a, b in pairs:
        if b in s: continue
        assert a in s, (fn, a[:60]); s = s.replace(a, b, 1)
    p.write_text(s)
edit("find.py", [('if path in ("/find.js", "/find.css"):', 'if path in ("/find.js", "/find.css", "/snap.js"):')])
h = Path("static/index.html"); s = h.read_text()
s = re.sub(r'v=1221\w', V, s)
m = re.search(r'<script src="/find\.js\?v=\w+"></script>', s)
if "/snap.js" not in s:
    s = s[:m.end()] + f'\n<script src="/snap.js?{V}"></script>' + s[m.end():]
h.write_text(s)
f = Path("static/find.html"); f.write_text(re.sub(r'v=1221\w', V, f.read_text()))
print("patched")
