"""jellyfin_users_access.py (2026-12-19): every Jellyfin user, its library access and what it sees. No secrets."""
import json, os, urllib.request
K = os.environ["JELLYFIN_API_KEY"]
def get(p):
    r = urllib.request.Request("http://127.0.0.1:8096" + p, headers={"Authorization": f'MediaBrowser Token="{K}"'})
    return json.load(urllib.request.urlopen(r, timeout=15))
names = {f["ItemId"]: f["Name"] for f in get("/Library/VirtualFolders")}
for u in get("/Users"):
    p = u["Policy"]
    sees = [v["Name"] for v in get(f"/Users/{u['Id']}/Views")["Items"]]
    print(u["Name"], "| admin", p["IsAdministrator"], "| disabled", p["IsDisabled"], "| haspw", u.get("HasPassword"),
          "| last login", (u.get("LastLoginDate") or "never")[:10], "| allowed", [names.get(i, i[:8]) for i in p.get("EnabledFolders") or []],
          "| all", p.get("EnableAllFolders"), "| livetv", p.get("EnableLiveTvAccess"), "| sees", sees)
