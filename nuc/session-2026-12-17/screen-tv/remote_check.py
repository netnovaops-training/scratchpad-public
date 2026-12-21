"""12-18 check for the /screen remote (pad + TV-remote keys) and the resolution readout. Same routes as tv_check.py.
Run: py -3.14 remote_check.py -> prints results, shots/remote-*.png"""
from playwright.sync_api import sync_playwright
from tv_check_routes import route, SHOTS

with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, vp, dpr in [("desktop", {"width": 1440, "height": 900}, 1), ("phone", {"width": 390, "height": 844}, 3)]:
        pg = b.new_page(viewport=vp, device_scale_factor=dpr); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/*", route)
        pg.goto("http://x.test/screen/"); pg.click("#start"); pg.wait_for_timeout(4000)
        S = lambda: pg.evaluate("() => { const s = JSON.parse(localStorage.getItem('screen.v1') || '{}'); return [s.chan, s.wall, s.mVol, s.aVol]; }")
        pg.mouse.move(5, 5); print(name, "start", S())
        pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(300); print(name, "ArrowRight vol", S())
        pg.keyboard.press("ArrowUp"); pg.wait_for_timeout(800)
        print(name, "ArrowUp chan", S(), "tag:", pg.inner_text("#chanTag"), pg.evaluate("document.querySelector('#chanTag').classList.contains('on')"))
        pg.screenshot(path=str(SHOTS / f"remote-{name}.png"))
        pg.click("#remote .p-down"); pg.wait_for_timeout(500); print(name, "pad CH down", S())
        pg.click("#remote .p-left"); pg.wait_for_timeout(300); print(name, "pad VOL-", S())
        pg.click("#remote .p-ok"); pg.wait_for_timeout(800); print(name, "OK opens menu", not pg.evaluate("document.querySelector('#panel').hidden"))
        f0 = pg.evaluate("document.activeElement.textContent.trim().slice(0,20)")
        pg.keyboard.press("ArrowDown"); pg.keyboard.press("ArrowDown")
        print(name, "menu arrows focus", f0, "->", pg.evaluate("document.activeElement.textContent.trim().slice(0,20)"))
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        pg.click("#menuBtn"); pg.wait_for_timeout(500)
        pg.evaluate("document.querySelectorAll('#panel details').forEach(d => d.open = d.querySelector('summary').textContent.includes('TV and'))")
        for r in ["high", "low"]:
            pg.click(f"#res button:has-text('{r.title()}')"); pg.wait_for_timeout(4500)
            print(name, "res", r, "->", pg.inner_text("#resInfo"))
        pg.screenshot(path=str(SHOTS / f"remote-{name}-res.png"))
        print(name, "page errors:", errs)
