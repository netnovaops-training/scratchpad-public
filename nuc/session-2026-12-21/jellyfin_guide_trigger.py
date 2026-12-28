#!/usr/bin/env python3
"""Save, then remove (or restore) Jellyfin's own RefreshGuide schedule. 2026-12-21.
The guide now refreshes on demand (livetv/guide_on_demand.py); Jellyfin's every-24-h trigger would refresh it anyway.
  remove : save the trigger list to ~/archive/2026-12-21/jellyfin-refreshguide-triggers.json, then set it to []
  restore: put the saved list back (undo)
Run: ~/bin/pass run --env-file ~/nuc-homelab/.env -- python3 jellyfin_guide_trigger.py remove|restore
"""
import json, os, pathlib, sys, urllib.request

K = os.environ["JELLYFIN_API_KEY"].strip(); J = "http://127.0.0.1:8096"
SAVE = pathlib.Path.home() / "archive/2026-12-21/jellyfin-refreshguide-triggers.json"


def api(p, body=None):
    req = urllib.request.Request(J + p, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": f'MediaBrowser Token="{K}"', "Content-Type": "application/json"},
                                 method="GET" if body is None else "POST")
    t = urllib.request.urlopen(req, timeout=60).read()
    return json.loads(t) if t else None


task = next(x for x in (api("/ScheduledTasks") or []) if x.get("Key") == "RefreshGuide")
if sys.argv[1] == "remove":
    if not SAVE.exists():
        SAVE.write_text(json.dumps(task.get("Triggers", [])))
    api(f"/ScheduledTasks/{task['Id']}/Triggers", [])
elif sys.argv[1] == "restore":
    api(f"/ScheduledTasks/{task['Id']}/Triggers", json.loads(SAVE.read_text()))
task = next(x for x in (api("/ScheduledTasks") or []) if x.get("Key") == "RefreshGuide")
print("RefreshGuide triggers now:", task.get("Triggers"))
