"""12-20 afk: repeat visit (warm cache) for /home and relax: count 200 / 304 / memory-or-disk-cache responses and the
time to load. Usage: warm_load.py"""
import sys, time, collections
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    ctx = b.new_context(viewport={"width": 1600, "height": 900}); pg = ctx.new_page(); sign_in(pg)
    for name, url in (("home", "https://example.com/home/"), ("relax", "https://relax.example.com/")):
        pg.goto(url, wait_until="networkidle"); pg.wait_for_timeout(5000)
        st = collections.Counter(); kinds = collections.Counter()
        def on(r):
            fc = r.request.timing.get("responseStart", 0)
            st[r.status] += 1
            if r.status == 304: kinds[r.url.split("?")[0].rsplit(".", 1)[-1][:5]] += 1
        pg.on("response", on)
        cdp = ctx.new_cdp_session(pg); cdp.send("Network.enable"); cached = [0]
        cdp.on("Network.requestServedFromCache", lambda e: cached.__setitem__(0, cached[0] + 1))
        t0 = time.time(); pg.goto(url, wait_until="networkidle"); t = time.time() - t0
        print(name, "warm load", round(t, 2), "s; statuses", dict(st), "; 304 by type", dict(kinds), "; from cache", cached[0])
        pg.remove_listener("response", on)
