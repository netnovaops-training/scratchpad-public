"""12-19: signed-in check that the relax screensaver scene always has at least a light breeze (minWind .35):
calm/clear picks and the live feed keep gardenSky.tw >= .35; water variant breeze; 0 page errors."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:140]))
    sign_in(pg)
    for q in ("scene=ivy-pond&wx=clear", "scene=ivy-pond", "scene=ivy-pond&wx=storm"):
        pg.goto(f"https://relax.example.com/living.html?{q}", wait_until="networkidle")
        pg.wait_for_timeout(6000)
        r = pg.evaluate("""() => { const k = window.gardenSky, L = window.living;
            return k ? { tw: +k.tw.toFixed(2), wind: +k.wind.toFixed(2), minWind: L && L.minWind,
                         weather: L && L.root.dataset.weather,
                         v: [...document.scripts].map(s => s.src).find(s => s.includes('living.js')) } : null; }""")
        print(q, pg.url[:80], pg.title(), r, pg.evaluate("Object.keys(window).filter(k=>/garden|iving/i.test(k)).join()"))
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-19/relax-wind.jpg", type="jpeg", quality=70)
    print("errors", errs[:4])
    b.close()
