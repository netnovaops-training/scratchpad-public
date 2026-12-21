"""patch_lean_route.py (12-09, P2-UI-tickets-lean-optimize C2): serve tickets-app/lean/ at /tickets/lean/ beside live.
todo_api.live_route: /lean/<api> goes to the same API as live; /lean/<file> stays for tickets_app.
tickets_app.handle_get: /lean/ files from LEAN (same FILES list + img/*.webp + fonts/*.woff2).
CSP font-src gains 'self' (own-origin fonts for the lean copy). Exact-text patches; refuses if a target is missing."""
import pathlib, sys
L = pathlib.Path.home() / "learning-src"

def sub(path, old, new):
    s = path.read_text()
    if old not in s or s.count(old) != 1:
        sys.exit(f"REFUSED: target not found once in {path.name}: {old[:60]!r}")
    path.write_text(s.replace(old, new, 1))

ta = L / "tickets_app.py"
sub(ta, '''       "font-src https://fonts.gstatic.com; img-src''',
        '''       "font-src 'self' https://fonts.gstatic.com; img-src''')
sub(ta, '''_IMG = re.compile(r"img/(\d{1,4}|g-(?:down|up|work|finish|sky)-\d{1,2})\.jpg")''',
        '''_IMG = re.compile(r"img/(\d{1,4}|g-(?:down|up|work|finish|sky)-\d{1,2})\.jpg")
# 12-09 lean build (P2-UI-tickets-lean-optimize C2): a trimmed copy beside live at /tickets/lean/ (WebP cards,
# self-hosted fonts, data.js without stale rows). Same fixed-name rule: only these patterns can be read.
LEAN = H / "nuc-homelab" / "tickets-app" / "lean"
_IMGW = re.compile(r"img/(\d{1,4}|g-(?:down|up|work|finish|sky)-\d{1,2})\.webp")
_FONT = re.compile(r"fonts/[a-z]+(?:-[a-z]+){1,4}\.woff2")''')
sub(ta, '''    if path == "/beta/":
        name = "index.html"''',
        '''    if path.startswith("/lean/"):   # 12-09 lean build: files only (its API calls are mapped by todo_api.live_route)
        name = path[len("/lean/"):] or "index.html"
        if name in FILES:
            p, ctype = LEAN / name, FILES[name]
        elif _IMGW.fullmatch(name):
            p, ctype = LEAN / name, "image/webp"
        elif _FONT.fullmatch(name):
            p, ctype = LEAN / name, "font/woff2"
        else:
            return (404, '{"error":"not found"}', "application/json")
        try:
            return (200, p.read_bytes(), ctype)
        except OSError:
            return (404, '{"error":"not found"}', "application/json")
    if path == "/beta/":
        name = "index.html"''')

tt = L / "todo_api.py"
sub(tt, '''    if path == "/beta/api/progress":   # the app asks''',
        '''    if path == "/lean":   # 12-09 lean build (P2-UI-tickets-lean-optimize): trimmed copy beside live
        return path, "/tickets/lean/", False
    if path.startswith("/lean/"):   # its relative api/... calls go to the same API as the live app; files stay
        sub = path[len("/lean"):]
        if sub == "/api/progress":
            return "/api/progress", None, False
        if (method == "GET" and _APP_GET.fullmatch(sub)) or (method == "POST" and _APP_POST.fullmatch(sub)):
            return "/beta" + sub, None, False
        return path, None, False
    if path == "/beta/api/progress":   # the app asks''')
print("patched")
