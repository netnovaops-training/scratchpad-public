#!/usr/bin/env python3
"""Temporary Jellyfin user for Live TV screenshots (2026-12-02). argv: create | delete.
create: local user "shot-temp" (not admin, no deleting, General only, Live TV ON so the guide shows), random
password written to ~/sandbox/t-invite/out/shot-pw (mode 600, never printed). delete: removes user + file."""
import json, os, secrets, sys, urllib.request
K = os.environ["JELLYFIN_API_KEY"].strip(); J = "http://127.0.0.1:8096"; NAME = "shot-temp"
PW = os.path.expanduser("~/sandbox/t-invite/out/shot-pw"); GENERAL = "60d23ebc1a47ad938e1dc7bda591ffb4"
def api(m, p, body=None):
    r = urllib.request.Request(J + p, method=m, data=None if body is None else json.dumps(body).encode(),
                               headers={"Authorization": f'MediaBrowser Token="{K}"', "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=60) as resp:
        t = resp.read(); return json.loads(t) if t else None
u = next((x for x in api("GET", "/Users") if x["Name"] == NAME), None)
if sys.argv[1] == "create":
    pw = secrets.token_urlsafe(18)
    if not u:
        u = api("POST", "/Users/New", {"Name": NAME, "Password": pw})
    else:
        api("POST", f"/Users/{u['Id']}/Password", {"NewPw": pw, "ResetPassword": False})
    p = dict(u["Policy"]); p.update(IsAdministrator=False, EnableAllFolders=False, EnabledFolders=[GENERAL],
        EnableLiveTvAccess=True, EnableLiveTvManagement=False, EnableContentDeletion=False, IsHidden=True,
        EnableCollectionManagement=False, EnableSubtitleManagement=False, EnablePublicSharing=False)
    api("POST", f"/Users/{u['Id']}/Policy", p)
    open(PW, "w").write(pw); os.chmod(PW, 0o600); print("created", NAME)
elif sys.argv[1] == "delete":
    if u: api("DELETE", f"/Users/{u['Id']}")
    if os.path.exists(PW): os.remove(PW)
    print("deleted", NAME, "now present:", any(x["Name"] == NAME for x in api("GET", "/Users")))
