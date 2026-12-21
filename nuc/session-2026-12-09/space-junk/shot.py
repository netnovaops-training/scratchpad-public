import subprocess, sys, time
from playwright.sync_api import sync_playwright
root, tag, port = sys.argv[1], sys.argv[2], sys.argv[3]
srv = subprocess.Popen([sys.executable, "-m", "http.server", port, "--bind", "127.0.0.1", "-d", root], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, vp in (("phone", {"width": 390, "height": 844}), ("desktop", {"width": 1366, "height": 900})):
            ctx = b.new_context(viewport=vp, color_scheme="dark", device_scale_factor=2)
            pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
            pg.goto(f"http://127.0.0.1:{port}/index.html"); pg.wait_for_timeout(3000)
            pg.locator("#apps-sec").first.evaluate("e => e.scrollIntoView({block:'start', behavior:'instant'})"); pg.wait_for_timeout(4000)
            info = pg.evaluate("""() => ({drift: document.querySelectorAll('.belt .drift').length, sat: document.querySelectorAll('.belt .sat').length,
               specks: document.querySelectorAll('.belt .specks').length, sw: document.documentElement.scrollWidth})""")
            pg.screenshot(path=f"C:/tmp/junk/shots/{tag}-{name}.png")
            # CPU: idle 10 s, 4x throttle
            cdp = ctx.new_cdp_session(pg); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4}); cdp.send("Performance.enable")
            m0 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
            pg.wait_for_timeout(10000)
            m1 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
            busy = sum(m1[k] - m0[k] for k in ("TaskDuration",)) / 10 * 100
            print(tag, name, info, f"cpu {busy:.1f}%", errs[:3]); ctx.close()
        b.close()
finally:
    srv.terminate()
