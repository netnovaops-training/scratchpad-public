"""AFK 12-18: where are the birds? one flock forced to cross the middle, screenshots every 4 s, evening."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time=evening&wx=clear"); pg.wait_for_timeout(8000)
    pg.evaluate("(() => { const l = window.gardenSky.life; l.flocks.length = 0; l.flock(); const g = l.flocks[0]; g.x = .25; g.y = .3; g.vx = Math.abs(g.vx) || .03; g.vy = 0; g.ang = 0; g.life = 60; })()")
    for i in range(3):
        pg.wait_for_timeout(4000)
        pg.screenshot(path=f"life2-{i}.png", clip={"x": 85, "y": 0, "width": 1270, "height": 380})
        print(i, pg.evaluate("(() => { const g = window.gardenSky.life.flocks[0]; return g && {x: +g.x.toFixed(3), y: +g.y.toFixed(3), n: g.birds.length, t: +g.t.toFixed(1)}; })()"))
    b.close()
