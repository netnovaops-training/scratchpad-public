#!/usr/bin/env python3
"""Run Jellyfin's "Refresh Guide" task and wait (max 9 min) until it is idle; prints state, result, seconds."""
import json, os, time, urllib.request
K = os.environ["JELLYFIN_API_KEY"].strip(); J = "http://127.0.0.1:8096"
def api(p, m="GET"):
    r = urllib.request.urlopen(urllib.request.Request(J + p, method=m, headers={"Authorization": f'MediaBrowser Token="{K}"'}), timeout=120)
    t = r.read(); return json.loads(t) if t else r.status
task = lambda: next(x for x in api("/ScheduledTasks") if x.get("Key") == "RefreshGuide")
api("/ScheduledTasks/Running/" + task()["Id"], "POST")
t0 = time.time(); time.sleep(10)
while time.time() - t0 < 540 and task()["State"] != "Idle":
    time.sleep(15)
s = task(); print(s["State"], (s.get("LastExecutionResult") or {}).get("Status"), int(time.time() - t0), "s")
