# 12-18 check: live water lab renders, reflection follows the sprites, rain rings, no errors.
from playwright.sync_api import sync_playwright
O = "D:/scratchpad/nuc/session-2026-12-18/water-lab/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]); errs = []
    pg = b.new_page(viewport={"width": 1280, "height": 720}); pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto("http://127.0.0.1:8598/lab/water/"); pg.wait_for_timeout(3000); pg.screenshot(path=O + "calm.png")
    pg.evaluate("document.getElementById('wind').value=.8; document.getElementById('rain').value=.8"); pg.wait_for_timeout(2500); pg.screenshot(path=O + "storm.png")
    print("errors:", errs[:3]); b.close()
