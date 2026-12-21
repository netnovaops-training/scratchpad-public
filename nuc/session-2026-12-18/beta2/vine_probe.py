"""12-19 probe: vines and far items appear across reloads (counts only) + one picture of a load with a vine."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 1020}); sign_in(pg); shot = False
    for i in range(5):
        pg.goto("https://example.com/home/ivy-beta/app/beta.html?time=day&wx=clear&xmas=0&add=hang", wait_until="networkidle"); pg.wait_for_timeout(4500)
        v, f = pg.evaluate("[document.querySelectorAll('.addon-hang .vine').length, document.querySelectorAll('.hang-far img').length]"); print("load", i, "vines", v, "far", f)
        if v and not shot: pg.screenshot(path="shot-vine.jpg", quality=85); shot = True
    b.close()
