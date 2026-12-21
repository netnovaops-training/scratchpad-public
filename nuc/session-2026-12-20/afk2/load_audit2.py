"""Inner living.html frame: files by type, plus JS heap, and how sounds are played (decoded buffers vs media elements)."""
from playwright.sync_api import sync_playwright
RT = "performance.getEntriesByType('resource').map(e=>[e.startTime|0,e.initiatorType,e.decodedBodySize|0,e.name.replace(/^https:\\/\\/relax\\.example\\.com/,'').slice(0,80)])"
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--enable-precise-memory-info"]); c = b.new_context(viewport={"width":1440,"height":900}); pg = c.new_page()
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(4000)
    fr = [f for f in pg.frames if "living.html" in f.url][0]
    fr.evaluate("performance.setResourceTimingBufferSize(3000)")
    h0 = pg.evaluate("performance.memory.usedJSHeapSize")>>20
    pg.click("#start"); pg.wait_for_timeout(30000)
    rs = fr.evaluate(RT)
    tot = {}
    for r in rs:
        ext = r[3].split("?")[0].rsplit(".",1)[-1][:6]; tot.setdefault(ext,[0,0]); tot[ext][0]+=1; tot[ext][1]+=r[2]
    print("frame files:", len(rs), "KB:", sum(r[2] for r in rs)//1024, {k:(v[0], v[1]//1024) for k,v in tot.items()})
    for r in sorted(rs, key=lambda r:-r[2])[:25]: print(f"   {r[2]//1024:6} KB {r[3]}")
    print("JS heap MB before Start", h0, "after", pg.evaluate("performance.memory.usedJSHeapSize")>>20)
    cdp = c.new_cdp_session(pg)
    print("process memory via CDP:", {m["name"]:round(m["value"]/2**20) for m in (cdp.send("Performance.enable") or cdp.send("Performance.getMetrics"))["metrics"] if "Heap" in m["name"]})
    b.close()
