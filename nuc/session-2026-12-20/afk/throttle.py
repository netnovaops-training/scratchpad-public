"""12-20 afk: fps + main-thread busy share of a live page with the CPU slowed (CDP throttling), like a TV / phone.
Usage: throttle.py <url> <label> [rates=1,4,6]   (signed in; GPU stays the PC's, so this is a CPU-only stress)"""
import sys, json
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
url, label = sys.argv[1], sys.argv[2]; rates = [float(r) for r in (sys.argv[3] if len(sys.argv) > 3 else "1,4,6").split(",")]
FR = """() => new Promise(ok => { const t = []; let l = performance.now(); const end = l + 8000;
  (function f(n) { t.push(n - l); l = n; if (n < end) requestAnimationFrame(f); else ok(t); })(l); })"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    ctx = b.new_context(viewport={"width": 1600, "height": 900}); pg = ctx.new_page(); sign_in(pg)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(12000)
    cdp = ctx.new_cdp_session(pg); cdp.send("Performance.enable")
    for r in rates:
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": r}); pg.wait_for_timeout(4000)
        m0 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
        fr = pg.evaluate(FR); fr.sort()
        m1 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
        busy = (m1["TaskDuration"] - m0["TaskDuration"]) / (m1["Timestamp"] - m0["Timestamp"])
        fps = len(fr) / (sum(fr) / 1000)
        print(f"{label} cpu x{r:g}: {fps:.1f} fps, p50 {fr[len(fr)//2]:.1f} ms, p95 {fr[int(len(fr)*.95)]:.1f} ms, main thread busy {busy*100:.0f}%")
