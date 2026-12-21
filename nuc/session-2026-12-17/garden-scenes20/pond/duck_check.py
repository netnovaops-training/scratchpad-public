"""12-17 duck check: residents paddle in (day), idle (bob / preen / shake), paddle off (rain). Crops of the back of
the pond -> ducks-live.png (rows: arriving, settled, leaving)."""
from playwright.sync_api import sync_playwright
from PIL import Image
import io
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1400, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:8731/index.html?scene=ivy-pond"); pg.wait_for_timeout(1500)
    pg.click("button[data-k=weather][data-v=calm]"); pg.click("button[data-k=time][data-v=day]")
    b = pg.locator(".stage").bounding_box(); s = b["width"] / 1536
    clip = {"x": b["x"] + 420 * s, "y": b["y"] + 180 * s, "width": 460 * s, "height": 90 * s}
    shot = lambda: Image.open(io.BytesIO(pg.screenshot(clip=clip))).convert("RGB")
    rows = []
    for at in (3, 6, 9, 14, 20):
        pg.wait_for_timeout(3000 if at > 3 else 3000); rows.append(shot())
    print(pg.evaluate("[...document.querySelectorAll('.actor')].map(a => getComputedStyle(a).opacity.slice(0,4)).join(' ')"))
    pg.evaluate("living.scene.residents && 0")
    pg.click("button[data-k=weather][data-v=rain]")
    for _ in range(3): pg.wait_for_timeout(5000); rows.append(shot())
    print(pg.evaluate("[...document.querySelectorAll('.actor')].map(a => getComputedStyle(a).opacity.slice(0,4)).join(' ')"))
    w, h = rows[0].size; sh = Image.new("RGB", (w, h * len(rows)))
    for i, r in enumerate(rows): sh.paste(r, (0, i * h))
    sh.save("ducks-live.png"); print("errors:", errs); br.close()
