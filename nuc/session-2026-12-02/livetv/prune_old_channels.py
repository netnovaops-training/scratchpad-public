#!/usr/bin/env python3
"""Remove Live TV channels Jellyfin kept from deleted tuners (2026-12-02: after swapping the Xumo tuner for the
merged list, 1460 channels showed: 600 current + 860 stale copies). A channel is current when its
(number, name) pair is in /livetv/channels.m3u. argv: --delete to act; default lists counts only."""
import json, os, re, sys, urllib.request
K = os.environ["JELLYFIN_API_KEY"].strip(); J = "http://127.0.0.1:8096"
def api(p, m="GET"):
    r = urllib.request.urlopen(urllib.request.Request(J + p, method=m, headers={"Authorization": f'MediaBrowser Token="{K}"'}), timeout=120)
    t = r.read(); return json.loads(t) if t else r.status
m = open(os.path.expanduser("~/nuc-homelab/livetv/out/channels.m3u")).read()
cur = set(re.findall(r'tvg-chno="(\d+)"[^,]*,([^\n]+)', m))
it = api("/LiveTv/Channels?Limit=5000")["Items"]
old = [x for x in it if (str(x.get("Number")), x["Name"]) not in cur]
print("current", len(it) - len(old), "stale", len(old))
if "--delete" in sys.argv:
    bad = 0
    for x in old:
        try: api(f"/Items/{x['Id']}", "DELETE")
        except Exception as e: bad += 1; err = e
    print("deleted", len(old) - bad, "failed", bad, (err if bad else ""))
    print("now", api("/LiveTv/Channels?Limit=0")["TotalRecordCount"])
