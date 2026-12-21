"""12-19: hang add-on light check (signed in): engine sky.sunAt present, shade strength, rim-lit branches, flare
canvas pixels, console errors; screenshot per time of day (day, evening)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-18/beta2/"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 1020})
    errs = []; pg.on("console", lambda m: m.type == "error" and "cloudflareinsights" not in m.text and errs.append(m.text)); pg.on("pageerror", lambda e: errs.append(str(e)))
    sign_in(pg)
    for t in ("day", "evening"):
        pg.goto(f"https://example.com/home/ivy-beta/app/beta.html?time={t}&wx=clear&add=hang&xmas=0", wait_until="networkidle"); pg.wait_for_timeout(8000)
        print(t, pg.evaluate("""() => { const f = document.querySelector('.hang-flare'), box = document.querySelector('.addon-hang');
          let lit = 0; if (f) { const d = f.getContext('2d').getImageData(0, 0, f.width, f.height).data; for (let i = 3; i < d.length; i += 4) if (d[i]) lit++; }
          return { sunAt: window.gardenSky && window.gardenSky.sunAt, shade: box && box.style.getPropertyValue('--shade'),
            rim: [...document.querySelectorAll('.hang-branch')].map(b => b.style.filter.slice(0, 40)), flarePx: lit,
            shades: document.querySelectorAll('.hang-shade').length }; }"""))
        pg.screenshot(path=OUT + f"light-{t}.jpg", quality=85)
    print("errors:", errs); b.close()
