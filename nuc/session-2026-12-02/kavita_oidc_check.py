# READ-ONLY (2026-12-02): show Kavita's OIDC settings that decide what a NEW guest gets on first sign-in
# (default roles / libraries / sync). Prints setting names and non-secret values only (no secret, no keys).
import json, sqlite3, urllib.request, urllib.parse
B = "http://127.0.0.1:8089"
db = sqlite3.connect("/k/kavita.db")
key = db.execute("select Key from AppUserAuthKey where ExpiresAtUtc is null or ExpiresAtUtc > datetime('now') order by Id limit 1").fetchone()[0]
db.close()
def call(m, p, body=None, tok=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    r = urllib.request.Request(B + p, method=m, data=None if body is None else json.dumps(body).encode(), headers=h)
    with urllib.request.urlopen(r, timeout=60) as resp:
        return json.loads(resp.read())
tok = call("POST", "/api/Plugin/authenticate?" + urllib.parse.urlencode({"apiKey": key, "pluginName": "homelab-setup"}))["token"]
s = call("GET", "/api/Settings", tok=tok)
o = s.get("oidcConfig") or {}
for k, v in o.items():
    if any(w in k.lower() for w in ("secret", "key", "clientid")): v = "<hidden>"
    print(k, "=", v)
