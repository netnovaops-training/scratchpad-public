"""patch_direct.py - abyss-direct: household (SSO) accounts may send (Jason 12-21 "1 yes"), plus the /d/send page.
Run on the NUC from anywhere. Backs up direct.py to ~/archive/2026-12-21/direct.py.before-household."""
import pathlib, shutil
ROOT = pathlib.Path.home() / "nuc-homelab" / "abyss" / "direct"
p = ROOT / "direct.py"
arc = pathlib.Path.home() / "archive" / "2026-12-21" / "direct.py.before-household"
if not arc.exists():
    shutil.copy2(p, arc)
s = p.read_text()

def rep(old, new, n=1):
    global s
    assert s.count(old) == n, (old, s.count(old))
    s = s.replace(old, new)

rep("ROUTES (Caddy: abyss.example.com; /api/dsend/* behind forward_auth + admin_only; all of them log_skip)",
    "ROUTES (Caddy: abyss.example.com; /api/dsend/* and /d/send behind the household forward_auth; all log_skip)")
rep("    GET  /d/{id}                      public the download page",
    "    GET  /d/send                      sender the household send page (pick -> Share -> Copy; Novashare hands files)\n"
    "    GET  /d/{id}                      public the download page")
rep("AUTH: admin = X-Auth-Email in ABYSS_ADMIN_EMAILS AND Caddy's X-Abyss-Proxy secret (same rule as abyss/app.py admin()).\n"
    "Each send is bound to the admin who started it.",
    "AUTH: sender = any signed-in household (SSO) account: a non-empty X-Auth-Email AND Caddy's X-Abyss-Proxy secret\n"
    "(Caddy sets the email from its household forward_auth; Jason 12-21 opened sending to household accounts, it was\n"
    "admin only). Each send is bound to the account that started it; 128 MB per account, 512 MB in all.")
rep('STATIC_FILES = {"d.js": "text/javascript", "dsend.js": "text/javascript", "d.css": "text/css"}',
    'STATIC_FILES = {"d.js": "text/javascript", "dsend.js": "text/javascript", "s.js": "text/javascript", "d.css": "text/css"}\n'
    'HANDOFF = os.environ.get("DIRECT_HANDOFF_ORIGIN", "").strip().rstrip("/")   # Novashare origin for the /d/send handoff')
rep('''def admin(request: Request) -> str:
    """The signed-in admin's email, or "" (X-Auth-Email counts only with Caddy's proxy secret)."""
    if not proxied(request):
        return ""
    email = (request.headers.get("x-auth-email") or "").strip().lower()
    return email if email and email in ADMINS else ""''',
'''def admin(request: Request) -> str:
    """The signed-in sender's email, or "". Any household account counts (Caddy's forward_auth only lets household
    SSO accounts reach /api/dsend and sets X-Auth-Email); the email counts only with Caddy's proxy secret."""
    if not proxied(request):
        return ""
    email = (request.headers.get("x-auth-email") or "").strip().lower()
    return email if email and "@" in email and len(email) <= 254 else ""''')
rep('return err(403, "Only Jason can send.")', 'return err(403, "Sign in to send.")')
rep('''@app.get("/d/{sid}")
async def page(sid: str):''',
'''@app.get("/d/send")
async def send_page(request: Request):
    """The household send page. Caddy gates it with forward_auth; checked here too (no proxy secret = no page)."""
    if not admin(request):
        return err(403, "Sign in to send.")
    import html
    with open(os.path.join(STATIC, "s.html"), encoding="utf-8") as f:
        body = f.read()
    ok = re.match(r"^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?$", HANDOFF)
    return HTMLResponse(body.replace("@@HANDOFF@@", html.escape(HANDOFF if ok else "")))


@app.get("/d/{sid}")
async def page(sid: str):''')
rep("from fastapi.responses import FileResponse, JSONResponse, StreamingResponse",
    "from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse")
p.write_text(s)
print("direct.py patched")

# Drop the now-unused admin list and fix the list route wording.
s = p.read_text()
old = 'ADMINS = {e.strip().lower() for e in os.environ.get("ABYSS_ADMIN_EMAILS", "").split(",") if e.strip()}\n'
assert s.count(old) == 1
s = s.replace(old, "")
assert s.count('"Only Jason can see sends."') == 1
s = s.replace('"Only Jason can see sends."', '"Sign in to see sends."')
p.write_text(s)

t = ROOT / "test_direct.py"
arc = pathlib.Path.home() / "archive" / "2026-12-21" / "test_direct.py.before-household"
if not arc.exists():
    shutil.copy2(t, arc)
s = t.read_text()
old = '''r, _ = new_send(10, hdr={**PUB, "x-auth-email": "evil@x.test"})
check("start as a non-admin -> 403", r.status_code == 403)'''
assert s.count(old) == 1
s = s.replace(old, '''r, _ = new_send(10, hdr={**PUB, "x-auth-email": ""})
check("start with no signed-in email -> 403", r.status_code == 403)
r, _ = new_send(10, hdr={**PUB, "x-auth-email": "house@x.test"})
check("start as a household account (not admin) -> 200", r.status_code == 200)
if r.status_code == 200:
    c.post("/api/dsend/%s/cancel" % r.json()["id"], headers={**PUB, "x-auth-email": "house@x.test"})
check("household send page without the proxy secret -> 403", c.get("/d/send").status_code == 403)
pg = c.get("/d/send", headers=A)
check("household send page signed in -> 200, handoff origin filled",
      pg.status_code == 200 and 'content="https://drop.example.test"' in pg.text and "@@HANDOFF@@" not in pg.text)
check("s.js is served", c.get("/d/static/s.js").status_code == 200)''')
old = 'os.environ.update('
assert s.count(old) == 1
s = s.replace(old, 'os.environ.update(DIRECT_HANDOFF_ORIGIN="https://drop.example.test", ')
t.write_text(s)
print("test_direct.py patched")
