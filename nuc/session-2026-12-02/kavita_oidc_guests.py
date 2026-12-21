# LIVE (2026-12-02, Jason: guests get the book library, "nothing else"): Kavita OIDC provisioning ON, so a
# person who passes the household sign-in AND holds the "read" grant (Caddy /read gate) gets a Kavita account on
# first sign-in with ONLY the Guest library (id from name) and only the Login + Read Only roles (Jason: no one writing data). Settings
# are read, changed in these fields, and posted back whole; the OIDC secret is never printed.
import json, sqlite3, urllib.request, urllib.parse
B = "http://127.0.0.1:8089"
db = sqlite3.connect("/k/kavita.db")
key = db.execute("select Key from AppUserAuthKey where ExpiresAtUtc is null or ExpiresAtUtc > datetime('now') order by Id limit 1").fetchone()[0]
db.close()
def call(m, p, body=None, tok=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    r = urllib.request.Request(B + p, method=m, data=None if body is None else json.dumps(body).encode(), headers=h)
    try:
        resp = urllib.request.urlopen(r, timeout=60)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{m} {p} -> {e.code}: {e.read()[:300]!r}")
    with resp:
        t = resp.read(); return json.loads(t) if t else None
tok = call("POST", "/api/Plugin/authenticate?" + urllib.parse.urlencode({"apiKey": key, "pluginName": "homelab-setup"}))["token"]
roles = call("GET", "/api/Account/roles", tok=tok)
gid = next(l["id"] for l in call("GET", "/api/Library/libraries", tok=tok) if l["name"] == "Guest library")
s = call("GET", "/api/Settings", tok=tok)
s["oidcConfig"].update(provisionAccounts=True, defaultLibraries=[gid], defaultRoles=[r for r in roles if r in ("Login", "Read Only")],
                       syncUserSettings=False, defaultAgeRestriction=0)
call("POST", "/api/Settings", s, tok=tok)
o = call("GET", "/api/Settings", tok=tok)["oidcConfig"]
print("roles available:", roles)
print("provision", o["provisionAccounts"], "| default libraries", o["defaultLibraries"], "| default roles", o["defaultRoles"])
