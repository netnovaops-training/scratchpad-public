"""AFK 12-18: does the hurricane SHOW? relax preview, parent page with Choose weather = summer day hurricane, after 15 s:
engine wind / rain / cloud, the frame's data-weather, rain drop count, screenshot. Compare with clear."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    for wx in ("hurricane", "clear"):
        pg.goto("http://127.0.0.1:8598/"); pg.evaluate(f"localStorage.setItem('screen.v1', JSON.stringify({{mode: 'pinned', season: 'summer', time: 'day', wx: '{wx}'}}))")
        pg.reload(); pg.wait_for_timeout(2500); pg.click("#start"); pg.wait_for_timeout(15000)
        fr = pg.frame(name=None) if False else [f for f in pg.frames if "living.html" in f.url][0]
        print("frame url:", fr.url, "pWx:", pg.input_value("#pWx")); print(wx, fr.evaluate("(() => { const k = window.gardenSky, L = window.living; return {weather: document.querySelector('#scene').dataset.weather, wind: +k.wind.toFixed(2), rain: +k.rain.toFixed(2), cloud: +k.cloud.toFixed(2), drops: L.fx.drops.filter(d => d.on !== false).length, lvl: L.fx.lvl}; })()"))
        pg.screenshot(path=f"hurr-{wx}.png")
    print("errors:", errs); b.close()
