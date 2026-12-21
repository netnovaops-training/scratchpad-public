"""12-20 afk2: blocky mirror patch - current vs pre-w44 living-sky.js (served via route) vs calm wind. Night, left pond."""
from playwright.sync_api import sync_playwright
from PIL import Image
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk2/"
pre = open(OUT + "sky-pre-w44.js", encoding="utf-8").read()
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"]); ims = []
    for n in ("now", "pre-w44", "calm"):
        pg = b.new_page(viewport={"width": 1600, "height": 900})
        if n == "pre-w44": pg.route(lambda u: "living-sky.js" in u, lambda r: r.fulfill(status=200, body=pre, content_type="application/javascript"))
        pg.goto("https://relax.example.com/living.html?time=night&wx=clear", wait_until="load"); pg.wait_for_timeout(8000)
        if n == "calm": pg.evaluate("() => Object.assign(window.gardenSky, {wind: 0, tw: 0, gale: 0, tg: 0})"); pg.wait_for_timeout(4000)
        pg.screenshot(path=f"{OUT}blk2-{n}.png"); ims.append(Image.open(f"{OUT}blk2-{n}.png")); pg.close()
    box = (160, 315, 720, 585); h = box[3] - box[1]
    sheet = Image.new("RGB", (box[2] - box[0], h * 3))
    for i, im in enumerate(ims): sheet.paste(im.crop(box), (0, i * h))
    sheet.save(f"{OUT}blk2-sheet.png"); print("ok")
