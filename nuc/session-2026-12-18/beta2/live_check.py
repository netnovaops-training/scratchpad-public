"""12-19 signed-in check of live /home after the tree-map sway went live: engine version, treemap flag, errors, picture,
two frames 0.4 s apart (diff mean) to show the trees still move."""
import sys, io
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops, ImageStat
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    for vw, vh in ((1440, 900), (412, 915)):
        pg = b.new_page(viewport={"width": vw, "height": vh})
        pg.on("console", lambda m: m.type == "error" and "cloudflareinsights" not in m.text and errs.append(m.text)); pg.on("pageerror", lambda e: errs.append(str(e)))
        sign_in(pg); pg.goto("https://example.com/home", wait_until="networkidle"); pg.wait_for_timeout(8000)
        print(vw, pg.evaluate("[...document.scripts].map(s => s.src).filter(s => /living-(sky|shader)/.test(s)).map(s => s.split('/').pop())"),
              "foliage req:", pg.evaluate("performance.getEntriesByType('resource').map(r => r.name).filter(n => /foliage/.test(n)).map(n => n.split('/').pop())"))
        a = Image.open(io.BytesIO(pg.screenshot())).convert("RGB"); pg.wait_for_timeout(400); c = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
        a.save(f"live-home-{vw}.jpg", quality=85); print(vw, "frame diff", round(ImageStat.Stat(ImageChops.difference(a, c).convert("L")).mean[0], 2))
        pg.close()
    print("errors:", errs[:6]); b.close()
