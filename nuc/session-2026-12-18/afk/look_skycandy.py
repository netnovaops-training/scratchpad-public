# 12-18 check: rainbow after rain (rain -> clear at a low sun), moon halo under thin cloud, super sunrise size.
from playwright.sync_api import sync_playwright
U = "http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer"
O = "D:/scratchpad/nuc/session-2026-12-18/afk/"
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    pg = b.new_page(viewport={"width": 1280, "height": 720}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(U + "&time=evening&wx=rain"); pg.wait_for_timeout(8000)
    pg.evaluate("LivingPick('clear')")
    for t in (10, 25, 45):
        pg.wait_for_timeout(15000 if t > 10 else 10000)
        print("after rain", t, "s:", pg.evaluate("({bow:+(gardenSky.bow||0).toFixed(2), rain:+gardenSky.rain.toFixed(2), cloud:+gardenSky.cloud.toFixed(2), sun:gardenSky.sunPos&&+gardenSky.sunPos.a.toFixed(2)})"))
    pg.screenshot(path=O + "rainbow.png"); pg.close()
    pg = b.new_page(viewport={"width": 1280, "height": 720}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(U + "&time=night&wx=clear"); pg.wait_for_timeout(6000)
    pg.evaluate("(()=>{const k=gardenSky; k.tc=.45; k.cloud=.45; k.quick=0})()"); pg.wait_for_timeout(4000)
    print("night thin cloud halo:", pg.evaluate("+(gardenSky.halo||0).toFixed(2)"), "cloud", pg.evaluate("+gardenSky.cloud.toFixed(2)"))
    pg.screenshot(path=O + "halo.png"); pg.close()
    print("errors:", errs[:3]); b.close()
