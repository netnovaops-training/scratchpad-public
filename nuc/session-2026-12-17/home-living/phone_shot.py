"""12-18 phone zoom-out check for /home: phone + desktop screenshots of the local test server (serve_test.py 8771)."""
import sys, pathlib
from playwright.sync_api import sync_playwright
out = pathlib.Path("shots"); out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, vp in [("phone", {"width": 390, "height": 844}), ("desktop", {"width": 1440, "height": 900})]:
        pg = b.new_page(viewport=vp); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:8771/home/"); pg.wait_for_timeout(5000)
        r = pg.evaluate("() => { const s = document.querySelector('.scene .stage'), c = document.querySelector('.scene');"
                        " return { stage: s && Math.round(s.getBoundingClientRect().width), scene: Math.round(c.getBoundingClientRect().height),"
                        " on: document.documentElement.classList.contains('scene-on') || document.body.classList.contains('scene-on') }; }")
        print(name, r, "errors", errs)
        pg.screenshot(path=str(out / f"zoom-{name}.png"))
    b.close()
