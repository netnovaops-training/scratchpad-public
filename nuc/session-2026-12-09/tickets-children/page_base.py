"""page_base.py URL LABEL [LOCAL_HTML] - signed-in cold baseline of one page: median of 5 phone loads (4x CPU) for
FCP/LCP/TBT/long tasks, requests + KB by host/type, DOM size, 10 s idle busy %, JS/CSS unused % (CDP coverage),
shots phone + desktop into C:/tmp/tix/page-LABEL/. With LOCAL_HTML the page's HTML is served from that file
to this test browser only (nothing changes on the server)."""
import sys, os, statistics
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
URL, LABEL = sys.argv[1], sys.argv[2]; LOCAL = sys.argv[3] if len(sys.argv) > 3 else None
OUT = f"C:/tmp/tix/page-{LABEL}"; os.makedirs(OUT, exist_ok=True)
INIT = r"""window.__lcp=0;window.__lt=[];
new PerformanceObserver(l=>{for(const e of l.getEntries())window.__lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true});
new PerformanceObserver(l=>{for(const e of l.getEntries())window.__lt.push(e.duration)}).observe({type:'longtask',buffered:true});"""
def ctx(b, st, w=390, **kw):
    c = b.new_context(viewport={"width": w, "height": 900}, storage_state=st, **kw)
    def h(route):
        if route.request.url.split("?")[0].rstrip("/") == URL.rstrip("/") and route.request.resource_type == "document":
            if LOCAL: return route.fulfill(path=LOCAL, content_type="text/html; charset=utf-8")
            r = route.fetch(); return route.fulfill(response=r)   # same path for both variants: fair timing
        if "/api/done" in route.request.url and os.environ.get("API_JSON"):
            return route.fulfill(path=os.environ["API_JSON"], content_type="application/json")
        route.continue_()
    c.route("**/*", h); return c
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    runs = []; net = {}
    for i in range(5):
        c = ctx(b, st); p = c.new_page(); p.add_init_script(INIT)
        cdp = c.new_cdp_session(p); cdp.send("Network.enable"); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
        urls, size = {}, {}
        cdp.on("Network.requestWillBeSent", lambda e: urls.__setitem__(e["requestId"], e["request"]["url"]))
        cdp.on("Network.loadingFinished", lambda e: size.__setitem__(e["requestId"], e["encodedDataLength"]))
        if i == 0:
            cdp.send("Profiler.enable"); cdp.send("Profiler.startPreciseCoverage", {"callCount": False, "detailed": True})
            cdp.send("DOM.enable"); cdp.send("CSS.enable"); cdp.send("CSS.startRuleUsageTracking")
            sheets = {}; cdp.on("CSS.styleSheetAdded", lambda e: sheets.__setitem__(e["header"]["styleSheetId"], e["header"]["length"]))
        p.goto(URL, wait_until="load"); p.wait_for_timeout(3000)
        runs.append(p.evaluate("""()=>{const f=performance.getEntriesByName('first-contentful-paint')[0];
          return {fcp:f?f.startTime:0,lcp:window.__lcp,tbt:window.__lt.reduce((s,d)=>s+Math.max(0,d-50),0),lt:window.__lt.length,dom:document.getElementsByTagName('*').length}}"""))
        if i == 0:
            jc = cdp.send("Profiler.takePreciseCoverage")["result"]; ju = jt = 0
            for e in jc:
                if not e["url"].startswith("https://example.com"): continue
                n = max((r["endOffset"] for f in e["functions"] for r in f["ranges"]), default=0)
                ju += min(n, sum(r["endOffset"] - r["startOffset"] for f in e["functions"] for r in f["ranges"] if r["count"] == 0)); jt += n
            used = {}
            for r in cdp.send("CSS.stopRuleUsageTracking")["ruleUsage"]:
                if r["used"]: used[r["styleSheetId"]] = used.get(r["styleSheetId"], 0) + r["endOffset"] - r["startOffset"]
            ct = sum(sheets.values()); cu = sum(used.values())
            print(f"coverage: JS {jt/1024:.1f} KB {100*ju/max(jt,1):.0f}% unused | CSS {ct/1024:.1f} KB {100*(ct-cu)/max(ct,1):.0f}% unused")
            for k, u in urls.items():
                host = u.split("/")[2]; ext = u.split("?")[0].rsplit(".", 1)[-1][:6] if "." in u.split("?")[0].rsplit("/", 1)[-1] else "page/api"
                key = f"{host} {ext}"; net.setdefault(key, [0, 0]); net[key][0] += 1; net[key][1] += size.get(k, 0) / 1024
        c.close()
    print("median:", {k: round(statistics.median(r[k] for r in runs)) for k in runs[0]})
    print("requests:", {k: (n, round(kb, 1)) for k, (n, kb) in sorted(net.items(), key=lambda x: -x[1][1])})
    c = ctx(b, st); p = c.new_page(); cdp = c.new_cdp_session(p); cdp.send("Performance.enable"); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    p.goto(URL, wait_until="load"); p.wait_for_timeout(3000)
    m = lambda: {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
    a = m(); p.wait_for_timeout(10000); z = m()
    print(f"idle 10 s: busy {100*(z['TaskDuration']-a['TaskDuration'])/10:.1f}% recalcs {int(z['RecalcStyleCount']-a['RecalcStyleCount'])}")
    c.close()
    for w in (390, 1366):
        c = ctx(b, st, w, device_scale_factor=1); p = c.new_page(); p.goto(URL, wait_until="load"); p.wait_for_timeout(2500)
        p.screenshot(path=f"{OUT}/{w}.png", full_page=True, animations="disabled"); c.close()
    b.close()
