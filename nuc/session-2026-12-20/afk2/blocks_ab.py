"""12-20 afk2: is the blocky dark patch on the left of the pond from the live mirror? relax living.html at night,
crop of the left pond with switches on/off. Usage: blocks_ab.py"""
from playwright.sync_api import sync_playwright
from PIL import Image
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk2/"
V = [("on", ""), ("mirror-off", "&off=mirror-live"), ("mirror0", "&mirror=0")]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900})
    ims = []
    for n, q in V:
        pg.goto(f"https://relax.example.com/living.html?time=night&wx=clear{q}", wait_until="load"); pg.wait_for_timeout(9000)
        pg.screenshot(path=f"{OUT}blk-{n}.png"); ims.append(Image.open(f"{OUT}blk-{n}.png"))
    W, H = ims[0].size
    box = (int(W * .0), int(H * .35), int(W * .45), int(H * .65))
    sheet = Image.new("RGB", ((box[2] - box[0]), (box[3] - box[1]) * len(ims)))
    for i, im in enumerate(ims): sheet.paste(im.crop(box), (0, i * (box[3] - box[1])))
    sheet.save(f"{OUT}blk-sheet.png"); print("ok", W, H)
