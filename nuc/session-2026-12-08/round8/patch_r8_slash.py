"""patch_r8_slash.py - /tickets/beta (no slash) came up unstyled on Jason's phone 12-08: the relative app.css / app.js
resolved to /tickets/app.css. beta_preview serves that path with a <base href="/tickets/beta/"> added. Run on the NUC:
python3 patch_r8_slash.py ~/learning-src/beta_preview.py"""
import sys

p = sys.argv[1]
s = open(p).read()
old = '''    if path in ("/beta", "/beta/"):
        name = "index.html"
'''
new = '''    if path == "/beta":   # 12-08: Jason opened /tickets/beta (no slash) on his phone: app.css / app.js resolved to
        # /tickets/app.css and the page came up unstyled. A <base> points the relative links into /tickets/beta/.
        try:
            html = (ROOT / "index.html").read_bytes().replace(b"<head>", b'<head><base href="/tickets/beta/">', 1)
        except OSError:
            return (404, '{"error":"not found"}', "application/json")
        return (200, html, "text/html")
    if path == "/beta/":
        name = "index.html"
'''
assert s.count(old) == 1
open(p, "w").write(s.replace(old, new))
print("patched")
