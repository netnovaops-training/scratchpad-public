"""12-20 reads cache check: relax at evening (sun flare) and night (moon glow + --night tint) after w47; screenshots
for the eye, 0 page errors expected. Usage: shot_flare.py"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk/size/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200])); sign_in(pg)
    for t in ("evening", "night"):
        pg.goto(f"https://relax.example.com/living.html?time={t}&wx=clear", wait_until="load"); pg.wait_for_timeout(10000)
        print(t, pg.evaluate("() => { const s = window.gardenSky || {}; return { sun: s.sunPos, moon: s.moonPos, night: document.body.style.getPropertyValue('--night') }; }"))
        pg.screenshot(path=f"{OUT}w47-{t}.png")
    print("errors", errs)
