#!/usr/bin/env python3
"""Point Jellyfin Live TV at the merged files (2026-12-02): one M3U tuner /livetv/channels.m3u and one XMLTV
guide /livetv/guide.xml, replacing the old Xumo-from-GitHub tuner + guide. Backup of the Live TV config is
written to ~/nuc-homelab/livetv/livetv-config.bak-<time>.json first. Then starts the guide refresh task.
Key: JELLYFIN_API_KEY from Pass (run via ~/bin/pass run --env-file ~/nuc-homelab/livetv.refs); never printed."""
import json, os, time, urllib.request
J = "http://127.0.0.1:8096"; KEY = os.environ["JELLYFIN_API_KEY"].strip()
def api(method, path, body=None):
    r = urllib.request.Request(J + path, method=method, data=None if body is None else json.dumps(body).encode(),
                               headers={"Authorization": f'MediaBrowser Token="{KEY}"', "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=120) as resp:
        t = resp.read(); return json.loads(t) if t else None
cfg = api("GET", "/System/Configuration/livetv")
bak = os.path.expanduser(f"~/nuc-homelab/livetv/livetv-config.bak-{time.strftime('%Y%m%d-%H%M%S')}.json")
json.dump(cfg, open(bak, "w"), indent=2); print("backup", bak)
for t in cfg.get("TunerHosts", []):
    api("DELETE", f"/LiveTv/TunerHosts?id={t['Id']}")
for l in cfg.get("ListingProviders", []):
    api("DELETE", f"/LiveTv/ListingProviders?id={l['Id']}")
api("POST", "/LiveTv/TunerHosts", {"Type": "m3u", "Url": "/livetv/channels.m3u", "FriendlyName": "Free TV (merged)",
                                    "ImportFavoritesOnly": False, "AllowHWTranscoding": False, "TunerCount": 0,
                                    "EnableStreamLooping": False, "IgnoreDts": True})
api("POST", "/LiveTv/ListingProviders?validateListings=false&validateLogin=false",
    {"Type": "xmltv", "Path": "/livetv/guide.xml", "EnableAllTuners": True})
tasks = api("GET", "/ScheduledTasks")
g = next(t for t in tasks if t.get("Key") == "RefreshGuide")
api("POST", f"/ScheduledTasks/Running/{g['Id']}"); print("guide refresh started")
