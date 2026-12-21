"""12-20 afk: 12 s CDP CPU profile of a live page (after 15 s settle); prints self time by function + file:line.
Usage: cpu_profile.py <url> [label]   (signed in, real GPU)"""
import sys, json, collections
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
url = sys.argv[1]; label = sys.argv[2] if len(sys.argv) > 2 else "page"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    ctx = b.new_context(viewport={"width": 1600, "height": 900}); pg = ctx.new_page(); sign_in(pg)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(15000)
    cdp = ctx.new_cdp_session(pg); cdp.send("Profiler.enable"); cdp.send("Profiler.setSamplingInterval", {"interval": 200})
    cdp.send("Profiler.start"); pg.wait_for_timeout(12000); prof = cdp.send("Profiler.stop")["profile"]
json.dump(prof, open(f"D:/scratchpad/nuc/session-2026-12-20/afk/prof-{label}.cpuprofile", "w"))
nodes = {n["id"]: n for n in prof["nodes"]}
dt = collections.Counter()
for sid, d in zip(prof["samples"], prof["timeDeltas"]): dt[sid] += d
self_t = collections.Counter()
for nid, us in dt.items():
    cf = nodes[nid]["callFrame"]; f = cf["url"].split("/")[-1].split("?")[0]
    self_t[f"{cf['functionName'] or '(anon)'} {f}:{cf['lineNumber'] + 1}"] += us
tot = sum(self_t.values())
print(label, "total sampled ms", round(tot / 1000))
for k, v in self_t.most_common(28): print(f"{v / 1000:8.1f} ms  {100 * v / tot:5.1f}%  {k}")
