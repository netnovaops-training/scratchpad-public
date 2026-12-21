"""home_cold.py URL - fresh signed-in browser (cold cache): wire bytes per request, plus 10 s of idle after load:
main-thread busy % (CDP Performance.getMetrics TaskDuration) and frames painted, at 4x CPU slowdown."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    c = b.new_context(viewport={"width": 390, "height": 900}, storage_state=st); p = c.new_page()
    cdp = c.new_cdp_session(p); cdp.send("Network.enable"); cdp.send("Performance.enable")
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    urls, size = {}, {}
    cdp.on("Network.responseReceived", lambda e: urls.__setitem__(e["requestId"], e["response"]["url"]))
    cdp.on("Network.loadingFinished", lambda e: size.__setitem__(e["requestId"], e["encodedDataLength"]))
    p.goto(sys.argv[1]); p.wait_for_load_state("networkidle")
    kinds = {}
    for k, v in size.items():
        u = urls.get(k, "?").split("?")[0]; ext = u.rsplit(".", 1)[-1] if "." in u.rsplit("/", 1)[-1] else "page/api"
        kinds.setdefault(ext, [0, 0]); kinds[ext][0] += 1; kinds[ext][1] += v / 1024
    print("by type:", {k: (n, round(kb, 1)) for k, (n, kb) in sorted(kinds.items(), key=lambda x: -x[1][1])})
    for k, v in sorted(size.items(), key=lambda x: -x[1])[:8]:
        print(f"{v/1024:7.1f} KB {urls.get(k,'?')[:100]}")
    m = lambda: {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
    a = m(); fr0 = p.evaluate("new Promise(r => { let n = 0; const t = performance.now(); (function f(){ n++; performance.now() - t < 10000 ? requestAnimationFrame(f) : r(n); })(); })")
    z = m()
    print("idle 10 s: main thread busy", round(100 * (z["TaskDuration"] - a["TaskDuration"]) / 10, 1), "%, frames", fr0,
          "| layouts", int(z["LayoutCount"] - a["LayoutCount"]), "style recalcs", int(z["RecalcStyleCount"] - a["RecalcStyleCount"]))
    b.close()
