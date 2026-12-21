"""12-19 live add-ons via Living.addons: which add-ons each scene loads (ivy-pond: hang+lanterns+plants; meadow: only
what it can carry), plants canvas, sunCover/shower values, errors. Relax (public) + /home (signed in), real GPU."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/"
JS = """() => ({ v: [...document.scripts].map(s => s.src).filter(s => /living\\.js|garden\\.js/.test(s)).map(s => s.split('/').pop()),
  addons: [...document.scripts].map(s => s.src).filter(s => /addons\\//.test(s)).map(s => s.split('addons/')[1]),
  lyr: !!document.querySelector('canvas.lyr'), lant: document.querySelectorAll('[class*=lantern]').length,
  cover: window.gardenSky && window.gardenSky.sunCover, scene: window.Living && Living.ctx && Living.ctx.scene.id })"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(pg.url[:60] + " " + str(e)[:200]))
    pg.on("console", lambda m: errs.append(pg.url[:60] + " " + m.text[:200]) if m.type == "error" and "cloudflareinsights" not in m.text else None)
    for u, shot in (("https://relax.example.com/living.html?time=evening&wx=clear&lanterns=1", "live-relax-evening"),
                    ("https://relax.example.com/living.html?time=night&wx=clear&lanterns=1", "live-relax-night"),
                    ("https://relax.example.com/living.html?scene=meadow&time=day", "live-relax-meadow")):
        pg.goto(u, wait_until="networkidle"); pg.wait_for_timeout(9000)
        print(shot, pg.evaluate(JS)); pg.screenshot(path=OUT + shot + ".png")
    sign_in(pg)
    pg.goto("https://example.com/home/", wait_until="networkidle"); pg.wait_for_timeout(10000)
    print("home", pg.evaluate(JS)); pg.screenshot(path=OUT + "live-home.png")
    print("errors", errs)
