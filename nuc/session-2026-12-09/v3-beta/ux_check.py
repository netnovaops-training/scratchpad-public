"""ux_check.py - pre-delivery UX numbers for /home-beta (local copy): tap targets < 44px, focusable things with no name,
decorations not hidden from screen readers, and the belt's cost (CDP layout/paint counts over 5 s, belt on vs Motion off)."""
import subprocess, sys, time
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8937", "--bind", "127.0.0.1", "-d", "C:/tmp/homebeta/beta"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 390, "height": 844}); pg.goto("http://127.0.0.1:8937/index.html")
        pg.wait_for_timeout(1500)
        small = pg.evaluate("""[...document.querySelectorAll('a[href],button')].filter(e => e.offsetParent).map(e => {
            const r = e.getBoundingClientRect(); return [e.className || e.tagName, Math.round(r.width), Math.round(r.height), (e.textContent||'').trim().slice(0,25)]; })
            .filter(x => x[1] < 44 || x[2] < 44)""")
        print("tap targets under 44px:", small[:12], "count", len(small))
        noname = pg.evaluate("""[...document.querySelectorAll('a[href],button')].filter(e => !(e.textContent.trim() || e.getAttribute('aria-label'))).length""")
        print("links/buttons with no name:", noname)
        print("decorations not aria-hidden:", pg.evaluate("[...document.querySelectorAll('.deco,.belt')].filter(e => e.getAttribute('aria-hidden') !== 'true').length"))
        cdp = pg.context.new_cdp_session(pg); cdp.send("Performance.enable")
        pg.locator("#apps-sec").scroll_into_view_if_needed(); pg.wait_for_timeout(800)
        def m():
            d = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
            return d["LayoutCount"], d["RecalcStyleCount"], d.get("TaskDuration", 0)
        for label in ("belt on", "motion off"):
            if label == "motion off": pg.click("#motion-btn"); pg.wait_for_timeout(500)
            a = m(); pg.wait_for_timeout(5000); z = m()
            print(f"{label}: layouts {z[0]-a[0]:.0f}, style recalcs {z[1]-a[1]:.0f}, main-thread task time {1000*(z[2]-a[2]):.0f} ms / 5 s")
        b.close()
finally:
    srv.terminate()
