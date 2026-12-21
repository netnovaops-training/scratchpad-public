import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("console", lambda m: errs.append(m.type + " " + m.text[:300]))
    sign_in(pg)
    pg.goto("https://example.com/home/ivy-beta/app/beta.html?xmas=0&wx=clear&plane=1&time=night", wait_until="networkidle"); pg.wait_for_timeout(6000)
    print(pg.evaluate("() => ({ gs: !!window.gardenSky, keys: window.gardenSky && Object.keys(window.gardenSky).join(',') })"))
    print("\n".join(errs[:15]))
