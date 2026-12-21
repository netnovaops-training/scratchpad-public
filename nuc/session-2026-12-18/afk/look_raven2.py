"""12-18: ravens any direction in the top band, one raven group at a time: spawn 30 flocks, report raven groups alive + angles."""
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]); pg = b.new_page(viewport={"width": 1440, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time=day&wx=clear"); pg.wait_for_timeout(9000)
    print(pg.evaluate("""(() => { const l = window.gardenSky.life, out = []; for (let k = 0; k < 40; k++) { l.flock();
      const r = l.flocks.filter(f => f.raven); out.push(r.length); if (l.flocks.length > 3) l.flocks.splice(0, 1); }
      const r = l.flocks.find(f => f.raven) || (l.flocks.length = 0, (() => { for (let k = 0; k < 50; k++) { l.flocks.length = 0; l.flock(); if (l.flocks[0].raven) return l.flocks[0]; } })());
      l.flocks.length = 0; l.flocks.push(r); r.x = .42; r.y = .1; r.vx = -.02; r.vy = .01; r.life = 60; r.t = 3;
      return {maxRavenGroupsAtOnce: Math.max(...out), y: r.y}; })()"""))
    pg.wait_for_timeout(2500); print(pg.evaluate("window.gardenSky.life.flocks.map(f => ({r: f.raven, x: +f.x.toFixed(2), y: +f.y.toFixed(2), t: +f.t.toFixed(1), life: f.life, n: f.birds.length, away: f.away}))")); pg.screenshot(path="ravens-dive.png", clip={"x": 0, "y": 0, "width": 1440, "height": 450})
    print("errors:", errs); b.close()
