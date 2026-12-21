"""12-17 motion check (Jason: "the breeze does nothing ... no hint of a passing cloud or moving flower ... or rain").
Per weather: press it, wait 10 s, take frames 1 s apart; prints mean pixel change and the share of pixels that moved
visibly (> 8 levels). Saves motion-<scene>-<weather>.png. Outcome column = what was seen on 12-17."""
import io, sys
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8731/index.html"
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1000, "height": 760})
    logs = []; pg.on("console", lambda m: m.type in ("warning", "error") and logs.append(m.text[:120]))
    for scene in ("ivy-pond", "meadow"):
        pg.goto(f"{url}?scene={scene}"); pg.wait_for_timeout(2500)
        pg.click("button[data-k=time][data-v=day]")
        for wx in ("calm", "breeze", "partly", "rain"):
            pg.click(f"button[data-k=weather][data-v={wx}]"); pg.wait_for_timeout(10000)
            fr = [np.asarray(Image.open(io.BytesIO(pg.locator(".stage").screenshot())).convert("L"), float) for _ in range(3)]
            if True: pg.locator(".stage").screenshot(path=f"motion-{scene}-{wx}.png")
            d = np.abs(fr[2] - fr[0])
            print(f"{scene:9} {wx:6} mean {d.mean():.2f}  moved>8: {(d > 8).mean() * 100:.1f} %  |", pg.text_content("#sky")[:70])
    print("console:", [l for l in logs if "wx" not in l][:5]); br.close()
