"""What live relax downloads before Start, after Start and idle (Resource Timing), and CPU when the tab is hidden."""
from playwright.sync_api import sync_playwright
RT = "performance.getEntriesByType('resource').map(e=>[e.startTime|0,e.initiatorType,e.decodedBodySize|0,e.name.replace(/^https:\\/\\/relax\\.example\\.com/,'').slice(0,70)])"
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(viewport={"width":1440,"height":900}); pg = c.new_page()
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(5000)
    pg.evaluate("performance.setResourceTimingBufferSize(2000)")
    tStart = pg.evaluate("performance.now()|0"); pg.click("#start"); pg.wait_for_timeout(8000)
    tIdle = pg.evaluate("performance.now()|0"); pg.wait_for_timeout(20000)
    rs = pg.evaluate(RT)
    for name, lo, hi in [("before Start", 0, tStart), ("Start+8s", tStart, tIdle), ("idle 20s", tIdle, 10**9)]:
        g = [r for r in rs if lo <= r[0] < hi]
        print(f"== {name}: {len(g)} files, {sum(r[2] for r in g)//1024} KB (decoded)")
        for r in sorted(g, key=lambda r: -r[2])[:25]: print(f"   {r[2]//1024:6} KB {r[1]:8} {r[3]}")
    cdp = c.new_cdp_session(pg); cdp.send("Performance.enable")
    task = lambda: {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}["TaskDuration"]
    t0 = task(); pg.wait_for_timeout(5000); vis = task() - t0
    pg.evaluate("Object.defineProperty(document,'visibilityState',{get:()=>'hidden'});Object.defineProperty(document,'hidden',{get:()=>true});document.dispatchEvent(new Event('visibilitychange'))")
    pg.wait_for_timeout(500); t0 = task(); pg.wait_for_timeout(5000); hid = task() - t0
    print("main-thread CPU seconds per 5 s: visible", round(vis, 2), "| hidden", round(hid, 2))
    b.close()
