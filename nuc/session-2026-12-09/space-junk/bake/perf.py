# Speed check for /home belt: idle main-thread %, frame rate and frames over 25 ms, 4x CPU throttle, 10 s per run.
import subprocess, sys, time
from playwright.sync_api import sync_playwright
root, tag, port = sys.argv[1], sys.argv[2], sys.argv[3]
srv = subprocess.Popen([sys.executable, "-m", "http.server", port, "--bind", "127.0.0.1", "-d", root], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
FPS = """() => new Promise(res => { let n = 0, slow = 0, last = performance.now(); const t0 = last;
  const f = (t) => { n++; if (t - last > 25) slow++; last = t; if (t - t0 < 10000) requestAnimationFrame(f); else res({fps: Math.round(n / ((t - t0) / 1000)), slow}); };
  requestAnimationFrame(f); })"""
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, vp in (("phone", {"width": 390, "height": 844}), ("desktop", {"width": 1366, "height": 900})):
            ctx = b.new_context(viewport=vp, color_scheme="dark"); pg = ctx.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
            pg.goto(f"http://127.0.0.1:{port}/index.html"); pg.wait_for_timeout(3000)
            pg.locator("#apps-sec").evaluate("e => e.scrollIntoView({block:'start', behavior:'instant'})"); pg.wait_for_timeout(2000)
            cdp = ctx.new_cdp_session(pg); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4}); cdp.send("Performance.enable")
            m = lambda: {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
            m0 = m(); fr = pg.evaluate(FPS); m1 = m()
            spin = pg.evaluate("() => [...document.querySelectorAll('.belt .world img')].map(i => getComputedStyle(i).animationName).filter(a => a === 'spin').length")
            print(f"{tag:5} {name:7} main-thread {100 * (m1['TaskDuration'] - m0['TaskDuration']) / 10:.1f}%  fps {fr['fps']}  slow frames {fr['slow']}  spinning {spin}  pieces {pg.evaluate('() => document.querySelectorAll(\".belt .drift\").length')}  errors {errs}")
            ctx.close()
        b.close()
finally:
    srv.terminate()
