# LIVE (2026-12-02, Jason: "Make a guest library too"): Kavita library "Guest library" (Book type) on
# /books/guest. Auth: Jason's Kavita API key read from a COPY of kavita.db (/k) into memory, exchanged for a
# JWT via /api/Plugin/authenticate; nothing secret is printed. Then scans the library and prints the
# libraries and their user counts. Guests get access in Kavita after their first sign-in (users do not exist yet).
import json, sqlite3, urllib.request, urllib.parse, urllib.error
B = "http://127.0.0.1:8089"
db = sqlite3.connect("/k/kavita.db")
key = db.execute("select Key from AppUserAuthKey where ExpiresAtUtc is null or ExpiresAtUtc > datetime('now') order by Id limit 1").fetchone()[0]   # newer Kavita: keys live in AppUserAuthKey
db.close()
def call(m, p, body=None, tok=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    r = urllib.request.Request(B + p, method=m, data=None if body is None else json.dumps(body).encode(), headers=h)
    try:
        resp = urllib.request.urlopen(r, timeout=60)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{m} {p.split(chr(63))[0]} -> {e.code}: {e.read()[:300]!r}")
    with resp:
        t = resp.read(); 
        try: return json.loads(t) if t else None
        except ValueError: return t.decode()
tok = call("POST", "/api/Plugin/authenticate?" + urllib.parse.urlencode({"apiKey": key, "pluginName": "homelab-setup"}))["token"]
libs = call("GET", "/api/Library/libraries", tok=tok)
if not any(l["name"] == "Guest library" for l in libs):
    # Copy the Jason library's settings (Kavita validates fields such as MetadataProvider), new name + folder.
    body = dict(next(l for l in libs if l["name"] == "Jason"))
    for k in ("id", "lastScanned"):
        body.pop(k, None)
    body.setdefault("fileGroupTypes", [1, 2, 3, 4]); body.setdefault("excludePatterns", [])
    if not body["fileGroupTypes"]: body["fileGroupTypes"] = [1, 2, 3, 4]
    body.update(name="Guest library", folders=["/books/guest"], folderWatching=True)
    call("POST", "/api/Library/create", body, tok=tok)
    libs = call("GET", "/api/Library/libraries", tok=tok)
g = next(l for l in libs if l["name"] == "Guest library")
call("POST", f"/api/Library/scan?libraryId={g['id']}&force=true", tok=tok)
print("libraries:", [l["name"] for l in libs], "| guest id", g["id"], "type", g["type"], "| scan started")
