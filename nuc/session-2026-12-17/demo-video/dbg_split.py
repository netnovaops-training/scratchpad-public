"""12-18 debug: day shot with the photo-row sky piece (.skyp) shown vs hidden, to find the square patches."""
import sys, os
from playwright.sync_api import sync_playwright
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--enable-gpu", "--use-angle=d3d11"]); pg = b.new_page(viewport={"width": 1600, "height": 900})
    if not sign_in(pg): sys.exit("sign-in failed")
    pg.goto("https://gallery.example.com/screen/living.html?scene=ivy-pond"); pg.wait_for_timeout(9000)
    pg.evaluate("window.gardenSet('season','summer');window.gardenSet('weather','partly');window.gardenSet('time','day')"); pg.wait_for_timeout(5000)
    clip = {"x": 160, "y": 120, "width": 1280, "height": 260}
    pg.screenshot(path="split/dbg-on.png", clip=clip)
    print(pg.evaluate("(() => { const s = document.querySelector('.skyp'); const r = s.getBoundingClientRect(); return [r.top, r.height, s.width, s.height, getComputedStyle(s).zIndex]; })()"))
    pg.evaluate("document.querySelector('.skyp').style.visibility='hidden'"); pg.wait_for_timeout(500)
    pg.screenshot(path="split/dbg-off.png", clip=clip)
    pg.evaluate("document.querySelector('.skyp').style.visibility='';document.querySelectorAll('.tint').forEach(e=>e.style.display='none')"); pg.wait_for_timeout(500)
    pg.screenshot(path="split/dbg-notint.png", clip=clip)
    b.close()
