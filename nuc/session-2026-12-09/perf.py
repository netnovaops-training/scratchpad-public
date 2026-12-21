"""perf.py - signed-in speed baseline/after for /tickets (P2-UI-tickets-lean-optimize C1/C3, 2026-12-09).
Usage: perf.py URL LABEL  -> C:/tmp/tix/perf-LABEL.json + shots-LABEL/*.png
Median of 5 per viewport (390 phone, 1366 desktop), CPU 4x slower via CDP. Measures FCP, LCP, TBT
(sum of long-task time over 50 ms), long tasks, requests, bytes on the wire (CDP encodedDataLength),
JS/CSS bytes unused (Playwright coverage), time until the live list is drawn (api/progress done + 1 frame).
"""
import json, os, statistics, sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in

URL, LABEL = sys.argv[1], sys.argv[2]
SH = f"C:/tmp/tix/shots-{LABEL}"
os.makedirs(SH, exist_ok=True)
INIT = r"""
window.__lcp = 0; window.__lt = [];
new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = e.startTime; }).observe({type:'largest-contentful-paint', buffered:true});
new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lt.push(e.duration); }).observe({type:'longtask', buffered:true});
"""


def one(b, state, w, cov):
    c = b.new_context(viewport={"width": w, "height": 900}, storage_state=state, color_scheme="dark")
    p = c.new_page(); p.add_init_script(INIT)
    cdp = c.new_cdp_session(p); cdp.send("Network.enable"); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    net = {"n": 0, "bytes": 0, "third": 0}
    def fin(e):
        net["bytes"] += e.get("encodedDataLength", 0)
    def req(e):
        net["n"] += 1
        if "example.com" not in e["request"]["url"]: net["third"] += 1
    cdp.on("Network.loadingFinished", fin); cdp.on("Network.requestWillBeSent", req)
    if cov:
        cdp.send("Profiler.enable"); cdp.send("Profiler.startPreciseCoverage", {"callCount": False, "detailed": True})
        cdp.send("DOM.enable"); cdp.send("CSS.enable"); cdp.send("CSS.startRuleUsageTracking")
        sheets = {}
        cdp.on("CSS.styleSheetAdded", lambda e: sheets.__setitem__(e["header"]["styleSheetId"], e["header"]))
    t_live = {}
    p.on("response", lambda r: t_live.setdefault("t", None) if "api/progress" in r.url else None)
    p.goto(URL, wait_until="load")
    p.wait_for_function("() => window.DATA && window.DATA.live === true", timeout=30000)
    live_ms = p.evaluate("performance.now()")
    p.wait_for_timeout(1500)
    m = p.evaluate("""() => { const f = performance.getEntriesByName('first-contentful-paint')[0];
      return {fcp: f ? f.startTime : null, lcp: window.__lcp, tbt: window.__lt.reduce((s,d)=>s+Math.max(0,d-50),0),
              longtasks: window.__lt.length, dom: document.getElementsByTagName('*').length}; }""")
    m.update(requests=net["n"], kb=round(net["bytes"] / 1024, 1), third_party=net["third"], live_ms=round(live_ms))
    if cov:
        jc = cdp.send("Profiler.takePreciseCoverage")["result"]
        cu = cdp.send("CSS.stopRuleUsageTracking")["ruleUsage"]
        jt = ju = 0
        for e in jc:
            if "example.com/tickets" not in e["url"]: continue
            src = cdp.send("Debugger.getScriptSource", {"scriptId": e["scriptId"]})["scriptSource"] if False else None
            n = max((r["endOffset"] for f in e["functions"] for r in f["ranges"]), default=0)
            # unused = ranges with count 0 nested in the whole-script range
            un = sum(r["endOffset"] - r["startOffset"] for f in e["functions"] for r in f["ranges"] if r["count"] == 0)
            jt += n; ju += min(un, n)
        ct = cu_used = 0
        for sid, h in sheets.items():
            if "example.com/tickets" not in (h.get("sourceURL") or ""): continue
            ct += h.get("length", 0)
        cu_used = sum(r["endOffset"] - r["startOffset"] for r in cu if r["used"] and sheets.get(r["styleSheetId"], {}).get("sourceURL", "").find("example.com/tickets") >= 0)
        m["js"] = {"kb": round(jt / 1024, 1), "unused_pct": round(100 * ju / jt, 1) if jt else 0}
        m["css"] = {"kb": round(ct / 1024, 1), "unused_pct": round(100 * (1 - cu_used / ct), 1) if ct else 0}
        p.screenshot(path=f"{SH}/list-{w}.png")
    c.close()
    return m


def main():
    out = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(); pg = ctx.new_page()
        if not sign_in(pg):
            print("SIGN-IN FAILED"); return
        state = ctx.storage_state(); ctx.close()
        for w in (390, 1366):
            runs = [one(b, state, w, cov=(i == 0)) for i in range(5)]
            med = {k: statistics.median([r[k] for r in runs if r.get(k) is not None])
                   for k in ("fcp", "lcp", "tbt", "longtasks", "requests", "kb", "third_party", "live_ms", "dom")}
            med["js"], med["css"] = runs[0]["js"], runs[0]["css"]
            out[w] = med
            print(LABEL, w, json.dumps(med))
        b.close()
    open(f"C:/tmp/tix/perf-{LABEL}.json", "w").write(json.dumps(out, indent=1))


main()
