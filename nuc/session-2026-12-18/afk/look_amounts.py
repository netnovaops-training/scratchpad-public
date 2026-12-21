"""AFK 12-18: petal / pollen levels follow a day amount and a slow ebb (spring day, then summer day, then a pollen pin)."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 720}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    for c in ("season=spring&time=day&wx=clear", "season=summer&time=day&wx=clear", "season=autumn&time=day&wx=clear"):
        pg.goto("http://127.0.0.1:8598/living.html?scene=ivy-pond&" + c); pg.wait_for_timeout(15000)
        print(c, pg.evaluate("(() => { const v = window.living.fx.lvl; return {petals: +v.petals.toFixed(2), pollen: +v.pollen.toFixed(2)}; })()"))
    pg.evaluate("document.querySelector('#scene').dataset.pollen = 'low'"); pg.wait_for_timeout(12000)
    print("autumn + pollen=low", pg.evaluate("+window.living.fx.lvl.pollen.toFixed(2)"))
    print("errors:", errs); b.close()
