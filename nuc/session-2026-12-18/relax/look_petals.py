"""12-18 petals: season/time the engine uses and the petal level (window.living.fx.lvl), for 4 pins + plain page."""
from playwright.sync_api import sync_playwright
CASES = ("season=summer&time=day&wx=hurricane", "season=spring&time=day&wx=clear", "season=spring&time=night&wx=clear", "")
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 720})
    for c in CASES:
        pg.goto(f"https://relax.example.com/living.html?scene=ivy-pond&{c}&v=w21"); pg.wait_for_timeout(12000)
        print(c or "(plain)", pg.evaluate("(() => { const L = window.living, r = document.querySelector('#scene'); return {season: r.dataset.season, real: r.dataset.realSeason || '', time: r.dataset.time, weather: r.dataset.weather, petals: L ? +L.fx.lvl.petals.toFixed(2) : null}; })()"))
        if c.startswith("season=spring&time=day"): pg.screenshot(path="petals-spring-day.png")
    b.close()
