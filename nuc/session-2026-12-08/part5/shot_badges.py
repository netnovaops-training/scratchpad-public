"""shot_badges.py - close-up shots of the part 5/8 badges + card decals (Pure + Nova), using shoot_preview's mock server.
Run from the preview folder: py -3.14 shot_badges.py OUTDIR"""
import sys, pathlib, importlib.util
from playwright.sync_api import sync_playwright
out = pathlib.Path(sys.argv[1]); sys.argv = [sys.argv[0], str(out / "_tmp")]
src = open("shoot_preview.py", encoding="utf-8").read()
exec(src[:src.index("SIZES = {")])   # mock API server + fixtures only
with sync_playwright() as p:
    b = p.chromium.launch()
    for th in ("pure", "nova"):
        pg = b.new_page(viewport={"width": 412, "height": 880}, device_scale_factor=2)
        pg.goto(URL); pg.wait_for_timeout(1200)
        pg.evaluate("t => document.documentElement.classList.toggle('nova', t === 'nova')", th)
        pg.click("[data-tab=Closed]"); pg.wait_for_timeout(400)
        c = pg.locator(".card", has=pg.locator(".deco")).first
        c.screenshot(path=str(out / f"card-{th}.png"))
        pg.evaluate("location.hash='t/1080'"); pg.wait_for_timeout(1500)
        pg.locator("[data-sec=six]").screenshot(path=str(out / f"six-{th}.png"))
    b.close()
print("ok")
