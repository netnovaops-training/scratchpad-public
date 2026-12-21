"""jellyfin_libs.py (2026-12-19): show Jellyfin libraries and what one user may see (no secrets printed).

~/bin/pass run --env-file ~/nuc-homelab/home-cards/home.refs -- python3 -I jellyfin_libs.py <UserName>
"""
import json
import os
import sys
import urllib.request

BASE = "http://127.0.0.1:8096"
KEY = os.environ["JELLYFIN_API_KEY"]


def get(path):
    req = urllib.request.Request(BASE + path, headers={"Authorization": f'MediaBrowser Token="{KEY}"'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


name = sys.argv[1]
u = next(x for x in get("/Users") if x["Name"] == name)
p = u["Policy"]
print("EnableAllFolders=", p.get("EnableAllFolders"), "EnabledFolders=", len(p.get("EnabledFolders") or []),
      "BlockedTags=", p.get("BlockedTags"), "MaxParentalRating=", p.get("MaxParentalRating"),
      "EnableAllChannels=", p.get("EnableAllChannels"))
enabled = set(p.get("EnabledFolders") or [])
print("-- server libraries (name | type | id8 | user allowed | paths)")
for f in get("/Library/VirtualFolders"):
    ok = p.get("EnableAllFolders") or f["ItemId"] in enabled
    print(f["Name"], "|", f.get("CollectionType"), "|", f["ItemId"][:8], "|", ok, "|", f.get("Locations"))
print("-- what the user actually sees (Views)")
for v in get(f"/Users/{u['Id']}/Views")["Items"]:
    print(v["Name"], "|", v.get("CollectionType"), "|", v["Id"][:8])
