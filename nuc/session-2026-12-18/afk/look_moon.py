"""AFK 12-18: the moon on the relax preview (living.html, real time = night): crop around it, desktop + phone."""
import sys
from playwright.sync_api import sync_playwright
tag = sys.argv[1] if len(sys.argv) > 1 else "after"
with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto("http://127.0.0.1:8598/living.html?scene=ivy-pond&v=" + tag); pg.wait_for_timeout(9000)
    info = pg.evaluate("(() => { const L = window.living, k = window.gardenSky; return {time: document.querySelector('#scene').dataset.time, cloud: k && k.cloud}; })()")
    pg.screenshot(path=f"moon-{tag}.png"); print(tag, info, "errors:", errs)
    b.close()
