"""Speed check (12-17): phone viewport, CPU x4, per theme: first card on screen, blocking time, bytes, requests. 3 runs, median."""
import os, sys, statistics, json
from playwright.sync_api import sync_playwright
INIT = """window.__lt=0; new PerformanceObserver(l=>{for(const e of l.getEntries()) window.__lt+=Math.max(0,e.duration-50)}).observe({type:'longtask',buffered:true});"""
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 412, "height": 900}); ctx.add_init_script(INIT); pg = ctx.new_page()
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
    cdp = ctx.new_cdp_session(pg); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4}); cdp.send("Network.enable"); cdp.send("Network.setCacheDisabled", {"cacheDisabled": True}); cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150, "downloadThroughput": 1600000/8*4, "uploadThroughput": 750000/8})
    for theme in ("deep-space", "garden"):
        pg.goto("https://example.com/home/"); pg.evaluate(f"localStorage.setItem('home-theme','{theme}')")
        res = []
        for _ in range(3):
            reqs = []; pg.on("request", lambda r: reqs.append(r.url))
            pg.goto("https://example.com/home/?r=" + str(len(res)), wait_until="load"); pg.wait_for_timeout(5000)
            m = pg.evaluate("""() => { const n = performance.getEntriesByType('navigation')[0];
              const r = performance.getEntriesByType('resource'); const fcp = performance.getEntriesByName('first-contentful-paint')[0];
              return {fcp: fcp ? Math.round(fcp.startTime) : null, load: Math.round(n.loadEventEnd), tbt: Math.round(window.__lt),
                      kb: Math.round(r.reduce((a, e) => a + (e.transferSize || 0), 0) / 1024), n: r.length,
                      js: r.filter(e => /\\.js/.test(e.name)).map(e => e.name.split('/').pop().split('?')[0]),
                      big: r.filter(e => e.transferSize > 40000).map(e => e.name.split("/").slice(-2).join("/").split("?")[0] + ":" + Math.round(e.transferSize/1024)), css: r.filter(e => /\\.css/.test(e.name)).length}; }""")
            pg.remove_listener("request", reqs.append) if False else None
            res.append(m)
        med = {k: statistics.median([r[k] for r in res]) for k in ("fcp", "load", "tbt", "kb", "n", "css")}
        print(theme, json.dumps(med), res[-1]["big"])
    b.close()
