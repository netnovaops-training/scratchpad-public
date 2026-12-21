"""12-20 afk2: live relax with water-v8 (now) vs water-v9 (served from disk via route), night + day, left pond crop.
Usage: water_ab.py"""
from playwright.sync_api import sync_playwright
from PIL import Image
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk2/"
png = open(OUT + "water-v9.png", "rb").read()
def v9(pg):
    pg.route(lambda u: "manifest.json" in u, lambda r: (lambda x: r.fulfill(response=x, body=x.text().replace("water-v8.png", "water-v9.png")))(r.fetch()))
    pg.route(lambda u: "water-v9.png" in u, lambda r: r.fulfill(status=200, body=png, content_type="image/png"))
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"]); shots = []
    for t in ("night", "day", "evening"):
        for n in ("v8", "v9"):
            pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            if n == "v9": v9(pg)
            pg.goto(f"https://relax.example.com/living.html?time={t}&wx=clear", wait_until="load"); pg.wait_for_timeout(9000)
            f = f"{OUT}wab-{t}-{n}.png"; pg.screenshot(path=f); shots.append(Image.open(f)); print(t, n, "errors", errs); pg.close()
    box = (165, 300, 900, 620); w, h = box[2] - box[0], box[3] - box[1]
    sheet = Image.new("RGB", (w * 2, h * 3))
    for i, im in enumerate(shots): sheet.paste(im.crop(box), ((i % 2) * w, (i // 2) * h))
    sheet.save(f"{OUT}wab-sheet.png")
