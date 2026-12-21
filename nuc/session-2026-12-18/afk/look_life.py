"""AFK 12-18: birds + contrail on the relax preview: summer day and evening pinned; spawn 2 flocks + a plane, screenshot
after 6 s and 14 s (crop of the sky), count live flocks / planes."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    for t in ("day", "evening"):
        pg.goto(f"http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time={t}&wx=clear"); pg.wait_for_timeout(8000)
        pg.evaluate("(() => { const l = window.gardenSky.life; l.flock(); l.flock(); l.plane(); })()")
        for s in (6, 14):
            pg.wait_for_timeout(8000 if s == 14 else 6000)
            pg.screenshot(path=f"life-{t}-{s}.png", clip={"x": 85, "y": 0, "width": 1270, "height": 380})
            print(t, s, pg.evaluate("(() => { const l = window.gardenSky.life; return {flocks: l.flocks.map(f => f.birds.length), planes: l.planes.map(p => p.pts.length)}; })()"))
    print("errors:", errs); b.close()
