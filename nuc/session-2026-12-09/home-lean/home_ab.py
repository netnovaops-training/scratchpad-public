"""home_ab.py URL LEAN_DIR - live /home vs lean files (served to this test browser only by Playwright routing;
nothing changes on the server). Both variants go through page.route (routing turns the HTTP cache off, so both
are cold and equal). Per variant, phone 390, 4x CPU: 5 loads -> median FCP/LCP/TBT/long tasks, then 2 x 10 s
idle -> main thread busy %, style recalcs. Then lean screenshots per theme into C:/tmp/tix/home-after/."""
import sys, os, statistics, mimetypes
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
URL, LEAN = sys.argv[1], sys.argv[2]
INIT = r"""window.__lcp=0;window.__lt=[];
new PerformanceObserver(l=>{for(const e of l.getEntries())window.__lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true});
new PerformanceObserver(l=>{for(const e of l.getEntries())window.__lt.push(e.duration)}).observe({type:'longtask',buffered:true});"""
def router(lean):
    def h(route):
        u = route.request.url.split("?")[0]
        if "/home/" in u:
            f = os.path.join(LEAN if lean else LEAN.replace("lean", "before"), u.split("/home/", 1)[1] or "index.html")
            if os.path.isfile(f) and u.endswith((".js", ".css")):
                return route.fulfill(path=f, content_type=mimetypes.guess_type(f)[0] + "; charset=utf-8")
        route.continue_()
    return h
def ctx(b, st, lean, w=390, **kw):
    c = b.new_context(viewport={"width": w, "height": 900}, storage_state=st, **kw); c.route("**/*", router(lean)); return c
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    for name, lean in (("live", False), ("lean", True)):
        runs = []
        for _ in range(5):
            c = ctx(b, st, lean); p = c.new_page(); p.add_init_script(INIT)
            cdp = c.new_cdp_session(p); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            p.goto(URL, wait_until="load"); p.wait_for_timeout(3000)
            runs.append(p.evaluate("""()=>{const f=performance.getEntriesByName('first-contentful-paint')[0];
              return {fcp:f?f.startTime:0,lcp:window.__lcp,tbt:window.__lt.reduce((s,d)=>s+Math.max(0,d-50),0),lt:window.__lt.length}}"""))
            c.close()
        med = {k: round(statistics.median(r[k] for r in runs)) for k in runs[0]}
        idle = []
        for _ in range(3):
            c = ctx(b, st, lean); p = c.new_page(); cdp = c.new_cdp_session(p)
            cdp.send("Performance.enable"); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            p.goto(URL, wait_until="load"); p.wait_for_timeout(3000)
            m = lambda: {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
            a = m(); p.wait_for_timeout(10000); z = m()
            idle.append((round(100 * (z["TaskDuration"] - a["TaskDuration"]) / 10, 1), int(z["RecalcStyleCount"] - a["RecalcStyleCount"])))
            frames = p.evaluate("document.getElementById('lens') ? document.getElementById('lens')._frames : -1")
            c.close()
        print(name, med, "idle busy % / recalcs:", idle, "canvas frames:", frames)
    os.makedirs("C:/tmp/tix/home-after", exist_ok=True)
    for theme in ("deep-space", "horizon", "aurora", "grove"):
        for w in (390, 1366):
            c = ctx(b, st, True, w, reduced_motion="reduce")
            c.add_init_script(f"try{{localStorage.setItem('home-theme','{theme}')}}catch(e){{}}")
            p = c.new_page(); p.goto(URL, wait_until="load"); p.wait_for_timeout(2500)
            p.screenshot(path=f"C:/tmp/tix/home-after/{theme}-{w}.png", full_page=True, animations="disabled"); c.close()
    b.close()
