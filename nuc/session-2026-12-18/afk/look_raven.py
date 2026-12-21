"""12-18: the Blender raven in the sky birds - force a raven flock mid-sky by day, shoot close crops a few times."""
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]); pg = b.new_page(viewport={"width": 1440, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time=day&wx=clear"); pg.wait_for_timeout(9000)
    print(pg.evaluate("""(() => { const l = window.gardenSky.life; let g; for (let k = 0; k < 50; k++) { l.flocks.length = 0; l.flock(); g = l.flocks[0]; if (g.raven && g.birds.length > 4) break; }
      g.x = .4; g.y = .25; g.vx = .01; g.vy = 0; g.ang = 0; g.life = 60; g.away = false; g.big = 1.4; return {raven: g.raven, n: g.birds.length}; })()"""))
    for i in range(3):
        pg.wait_for_timeout(1500)
        pg.screenshot(path=f"ravens-{i}.png", clip={"x": 360, "y": 60, "width": 720, "height": 360})
    print("errors:", errs)
    b.close()
