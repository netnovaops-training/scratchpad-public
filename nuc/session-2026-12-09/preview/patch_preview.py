"""Add a temporary owner-only /tickets/preview/ (afk branch files, real data) to tickets_app.py + todo_api.py.
Jason 12-09: "I'm not going to want a beta page when done. But I will want to preview it. And then approve it."
Remove after approval with unpatch (restore the .bak-preview-20261209 copies)."""
import pathlib
L = pathlib.Path.home() / "learning-src"

ta = L / "tickets_app.py"; s = ta.read_text()
a = "def handle_get(path):\n    \"\"\"GET path as todo_api sees it (prefix /tickets already stripped). -> (code, body, ctype) or None (not ours).\"\"\"\n"
b = a + '''    # 12-09 TEMPORARY preview (Jason: preview, then approve; no beta page kept): /preview/ serves the afk branch
    # worktree's files with the live data; /preview/api/* is rewritten to /beta/api/* by todo_api.live_route. Same
    # owner check as every /tickets path (todo_api.allowed). Removed after approval (restore *.bak-preview-20261209).
    if path == "/preview" or path.startswith("/preview/"):
        name = path[len("/preview/"):] if path.startswith("/preview/") else ""
        try:
            if name in ("", "index.html"):
                html = (PREVIEW / "index.html").read_bytes().replace(b"<head>", b'<head><base href="/tickets/preview/">', 1)
                return (200, html.replace(b"<title>", b"<title>PREVIEW: ", 1), "text/html")
            if name in FILES or _IMG.fullmatch(name):
                return (200, (PREVIEW / name).read_bytes(), FILES.get(name, "image/jpeg"))
        except OSError:
            pass
        return (404, '{"error":"not found"}', "application/json")
'''
assert s.count(a) == 1; s = s.replace(a, b, 1)
a2 = 'ROOT = H / "nuc-homelab" / "tickets-app" / "preview"\n'
assert s.count(a2) == 1; s = s.replace(a2, a2 + 'PREVIEW = H / "afk-wt" / "tickets-app" / "preview"   # 12-09 temporary, see handle_get\n', 1)
ta.write_text(s)

tp = L / "todo_api.py"; s = tp.read_text()
a = '    if path == "/beta/api/progress":   # the app asks for api/progress relative to itself (12-08: WAS ../api/progress)\n        return "/api/progress", None, False\n'
b = a + '''    # 12-09 TEMPORARY preview (tickets_app.handle_get /preview/): its API calls go to the same handlers as the live app
    if path == "/preview/api/progress":
        return "/api/progress", None, False
    if path.startswith("/preview/api/"):
        return "/beta" + path[len("/preview"):], None, False
'''
assert s.count(a) == 1; s = s.replace(a, b, 1)
tp.write_text(s)
print("patched")
