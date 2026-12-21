"""12-17 fluid check (Jason: "design the animations a little more fluid and believable").
For each change (time Day->Evening, Evening->Night, weather Sun->Rain, season Summer->Autumn) take a frame every
0.4 s for 4 s and print the change between frames. A jump = one big number then ~0; fluid = spread out.
Also reports the real frame interval (ms) and console errors. Outcome column = what was seen."""
import io
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1000, "height": 760})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:8731/index.html?scene=ivy-pond"); pg.wait_for_timeout(3000)
    pg.click("button[data-k=weather][data-v=calm]"); pg.click("button[data-k=time][data-v=day]"); pg.wait_for_timeout(6000)
    shot = lambda: np.asarray(Image.open(io.BytesIO(pg.locator(".stage").screenshot())).convert("RGB"), float)
    for k, v in (("time", "evening"), ("time", "night"), ("weather", "rain"), ("season", "autumn")):
        a = shot(); pg.click(f"button[data-k={k}][data-v={v}]"); seq = []
        for _ in range(10):
            pg.wait_for_timeout(400); b = shot(); seq.append(abs(b - a).mean()); a = b
        top = max(seq) / max(1e-6, sum(seq))
        print(f"{k}={v:8} steps " + " ".join(f"{x:4.1f}" for x in seq) + f" | biggest step = {top * 100:.0f} % of the change")
    ms = pg.evaluate("""() => new Promise(r => { const t = []; let p = performance.now();
      (function f(n) { t.push(n - p); p = n; if (t.length < 120) requestAnimationFrame(f); else r(t); })(p); })""")
    ms = sorted(ms[1:]); print(f"frame ms: median {ms[len(ms)//2]:.1f}  p95 {ms[int(len(ms)*.95)]:.1f}")
    pg.locator("body").screenshot(path="page-1000.png")
    pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(800); pg.screenshot(path="page-390.png", full_page=False)
    print("errors:", errs[:4]); br.close()
