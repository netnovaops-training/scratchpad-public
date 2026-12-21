"""12-08 Jason: "This is now going into production", "I don't want beta as the name". todo_api.py gets the LIVE
switch TRANSFER.md planned (never built until now): a small path rewrite at the top of do_GET / do_POST.
  LIVE = "app": /tickets/ is the ticket app ("Tickets"); its files and api/ticket/<No.>... map to the app handler
                (beta_preview.py, internal name); /tickets/t/<No.> -> 302 /tickets/#t/<No.> (old PDF / mail links);
                /tickets/beta[/] -> 308 /tickets/; /tickets/progress, /list -> 302 /tickets/;
                /tickets/old/... = the old pages with the prefix stripped (list, /old/t/<No.>, ...).
  LIVE = "old": everything exactly as before (rollback: set it, restart).
/stats, /done and every other path are untouched. Run on the NUC: python3 patch_live_switch.py"""
from pathlib import Path

P = Path.home() / "learning-src/todo_api.py"
s = P.read_text(encoding="utf-8")


def sub(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new, 1)


sub('''MAX_BODY = 8 * 1024
''', '''MAX_BODY = 8 * 1024
# 12-08 production switch (P2-UI-one-ticket-app-beta 8/8, Jason: "This is now going into production"): "app" = the
# ticket app is /tickets/ and the old pages live under /tickets/old/; "old" = as before. Rollback: "old" + restart.
LIVE = os.environ.get("TICKETS_LIVE", "old")
_APP_FILES = {"/app.js", "/app.css", "/ticket.js", "/data.js", "/graphs.js"}
_APP_GET = re.compile(r"/(?:api/ticket/\\d{1,6}(?:/pdf|/asks)?|api/shot/.+|img/[^/]+\\.jpg)")
_APP_POST = re.compile(r"/api/(?:ticket/\\d{1,6}/(?:answer|note|ask|rejudge|restore|share)|new)")


def live_route(path, method="GET"):
    """(path to handle, redirect or None, old?) for the LIVE switch. Only rewrites; never reads a file itself."""
    if path == "/beta/api/progress":   # the app asks for api/progress relative to itself (12-08: WAS ../api/progress)
        return "/api/progress", None, False
    if LIVE != "app":
        return path, None, False
    if path == "/old":
        return path, "/tickets/old/", True
    if path.startswith("/old/"):
        return path[4:], None, True
    m = re.fullmatch(r"/t/(\\d{1,6})/?", path)
    if m:
        return path, f"/tickets/#t/{m.group(1)}", False
    if path in ("/beta", "/beta/", "/progress", "/progress/", "/list", "/list/"):
        return path, "/tickets/", False
    if method == "GET" and (path in ("/", "/index.html")):
        return "/beta/", None, False
    if method == "GET" and (path in _APP_FILES or _APP_GET.fullmatch(path)):
        return "/beta" + path, None, False
    if method == "POST" and _APP_POST.fullmatch(path):
        return "/beta" + path, None, False
    return path, None, False
''')
sub('''    def do_GET(self):
        if not self.allowed():
            return
        path = self.path.split("?")[0]
''', '''    def redirect(self, code, loc):
        """12-08: a plain redirect (LIVE switch); loc is ours, never user input beyond a digits-only number."""
        self.send_response(code)
        self.send_header("Location", loc)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def do_GET(self):
        if not self.allowed():
            return
        path, to, old = live_route(self.path.split("?")[0])
        if to:
            return self.redirect(302 if "/#t/" in to else 308, to)
''')
sub('''        path = self.path.split("?")[0]
        if path == "/api/toggle":''', '''        path, to, old = live_route(self.path.split("?")[0], "POST")
        if to:
            return self.send(404, '{"error":"not found"}')   # a POST is never redirected
        if path == "/api/toggle":''')
P.write_text(s, encoding="utf-8")
print("patched")
