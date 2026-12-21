"""jellyfin_owner_folders.py (2026-12-19): give the owner account every Jellyfin library, and keep it that way.

Why: the SSO-Auth plugin (EnableFolderRoles=true) rewrites a user's library access at each web
sign-in from FolderRoleMappings. Only the guest role had a mapping, so user1@example.com was left with
0 libraries (app showed only Live TV). This adds a mapping for the owner role with every library
and sets the user's policy now. Prints names/ids/status codes only, never the API key.

~/bin/pass run --env-file ~/nuc-homelab/home-cards/home.refs -- python3 -I jellyfin_owner_folders.py user1@example.com
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8096"
KEY = os.environ["JELLYFIN_API_KEY"]


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={
        "Authorization": f'MediaBrowser Token="{KEY}"', "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, None


owner = sys.argv[1]
folders = [f["ItemId"] for f in call("GET", "/Library/VirtualFolders")[1] or []]
print("libraries:", len(folders))

# 1) SSO plugin rule, so the next web sign-in keeps the access.
plugin = next(p for p in call("GET", "/Plugins")[1] or [] if "SSO" in p["Name"])
st, cfg = call("GET", f"/Plugins/{plugin['Id']}/Configuration")
assert st == 200 and cfg, st
changed = 0
for name, prov in (cfg.get("OidConfigs") or {}).items():
    prov.pop("FolderRoleMappings", None)
    maps = prov.setdefault("FolderRoleMapping", [])
    mine = next((m for m in maps if m.get("Role") == owner), None)
    if mine is None:
        maps.append({"Role": owner, "Folders": folders})
    else:
        mine["Folders"] = folders
    changed += 1
    print("provider", name, "owner mapping ->", len(folders), "libraries")
st, _ = call("POST", f"/Plugins/{plugin['Id']}/Configuration", cfg)
print("save SSO config:", st, "providers changed:", changed)

# 2) The user's policy right now.
u = next(x for x in call("GET", "/Users")[1] or [] if x["Name"] == owner)
pol = u["Policy"]
pol["EnableAllFolders"] = False
pol["EnabledFolders"] = folders
st, _ = call("POST", f"/Users/{u['Id']}/Policy", pol)
print("save user policy:", st)
views = call("GET", f"/Users/{u['Id']}/Views")[1] or {"Items": []}
print("user now sees:", [v["Name"] for v in views["Items"]])
