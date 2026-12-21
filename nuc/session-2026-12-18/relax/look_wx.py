"""12-18 Choose weather reaches the pond: living.html with &wx=hurricane / snow; read the engine's sky and screenshot."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--enable-gpu", "--use-angle=d3d11"]); pg = b.new_page(viewport={"width": 1280, "height": 720})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    for wx in ("hurricane", "snow"):
        pg.goto(f"https://relax.example.com/living.html?scene=ivy-pond&season=summer&time=day&wx={wx}&v=w19b")
        pg.wait_for_timeout(12000)
        print(wx, pg.evaluate("(() => { const s = window.gardenSky; return s && {wind: +s.wind.toFixed(2), cloud: +s.cloud.toFixed(2), rain: +s.rain.toFixed(2), w: document.querySelector('#scene').dataset.weather}; })()"))
        pg.screenshot(path=f"wx-{wx}.png")
    print("errors:", errs[:3]); b.close()
