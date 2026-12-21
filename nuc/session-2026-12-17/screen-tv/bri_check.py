"""12-18 check for the /screen brightness dial: remote buttons, +/- keys, slider, OSD row, saved value.
Run: py -3.14 bri_check.py -> prints results, shots/bri-*.png"""
from playwright.sync_api import sync_playwright
from tv_check_routes import route, SHOTS

with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, vp, dpr in [("desktop", {"width": 1440, "height": 900}, 1), ("phone", {"width": 390, "height": 844}, 3)]:
        pg = b.new_page(viewport=vp, device_scale_factor=dpr); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/*", route)
        pg.goto("http://x.test/screen/"); pg.click("#start"); pg.wait_for_timeout(3000)
        B = lambda: pg.evaluate("() => [JSON.parse(localStorage.getItem('screen.v1')||'{}').bri, getComputedStyle(document.querySelector('#stage')).filter]")
        pg.mouse.move(5, 5); print(name, "start", B())
        pg.click("[data-bri='10']"); pg.click("[data-bri='10']"); pg.wait_for_timeout(200)
        print(name, "remote +2", B(), "osd:", pg.inner_text("#osd .osd-row[data-kind=bri] .osd-num"))
        pg.screenshot(path=str(SHOTS / f"bri-{name}.png"))
        pg.keyboard.press("-"); pg.keyboard.press("-"); pg.keyboard.press("-"); print(name, "key -3", B())
        pg.reload(); pg.wait_for_timeout(1500); print(name, "after reload", B())
        print(name, "errors", errs)
    b.close()
