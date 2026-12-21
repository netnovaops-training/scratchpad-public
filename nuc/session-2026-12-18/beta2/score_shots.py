"""12-19 plan part 5b realism set: ivy beta (tree map + hang add-on) at day, sunset, night, rain; desktop + phone.
One contact sheet (score_sheet.jpg) to score by eye; console errors listed."""
import sys, io
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
from PIL import Image
U = "https://example.com/home/ivy-beta/app/beta.html?xmas=0&add=hang&"
SET = [("day", "time=day&wx=clear"), ("sunset", "time=evening&wx=clear"), ("night", "time=night&wx=clear"), ("rain", "time=day&wx=rain")]
tiles = []
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    for vw, vh in ((1440, 900), (412, 915)):
        pg = b.new_page(viewport={"width": vw, "height": vh}); pg.on("pageerror", lambda e: errs.append(str(e))); sign_in(pg)
        for name, q in SET:
            pg.goto(U + q, wait_until="networkidle"); pg.wait_for_timeout(6000)
            im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB"); im.thumbnail((640, 420)); tiles.append((f"{name} {vw}", im))
        pg.close()
    b.close()
sh = Image.new("RGB", (4 * 640, 2 * 420), (30, 30, 30))
for i, (n, im) in enumerate(tiles): sh.paste(im, ((i % 4) * 640 + (640 - im.width) // 2, (i // 4) * 420))
sh.save("score_sheet.jpg", quality=85); print("page errors:", errs[:5])
