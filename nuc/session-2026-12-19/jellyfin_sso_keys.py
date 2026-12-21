"""Print SSO-Auth plugin config key names and FolderRoleMappings shape only (2026-12-19)."""
import json, os, urllib.request
K = os.environ["JELLYFIN_API_KEY"]
def get(p):
    r = urllib.request.Request("http://127.0.0.1:8096" + p, headers={"Authorization": f'MediaBrowser Token="{K}"'})
    return json.load(urllib.request.urlopen(r, timeout=15))
pl = next(p for p in get("/Plugins") if "SSO" in p["Name"])
cfg = get(f"/Plugins/{pl['Id']}/Configuration")
print("top keys:", list(cfg))
oc = cfg.get("OidConfigs")
print("OidConfigs type:", type(oc).__name__)
items = oc.items() if isinstance(oc, dict) else enumerate(oc or [])
for k, v in items:
    print("provider", k, "type", type(v).__name__, "keys:", [x for x in (v if isinstance(v, dict) else {})])
    frm = v.get("FolderRoleMappings") if isinstance(v, dict) else None
    print("  FolderRoleMappings:", json.dumps(frm)[:400])
