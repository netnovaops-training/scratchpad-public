"""12-17 sky check 2: meadow + ivy pond at day / evening (sun burst) / night (moon) / rain (storm deck). Shots sky2-*.png."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1000, "height": 760})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    for scene in ("meadow", "ivy-pond"):
        pg.goto(f"http://127.0.0.1:8731/index.html?scene={scene}"); pg.wait_for_timeout(2500)
        for tm, wx in (("day", "partly"), ("evening", "sun"), ("night", "sun"), ("day", "rain")):
            pg.click(f"button[data-k=weather][data-v={wx}]"); pg.click(f"button[data-k=time][data-v={tm}]")
            pg.evaluate("Object.assign(gardenSky,{cloud:gardenSky.tc,wind:gardenSky.tw,rain:gardenSky.tr})")
            pg.wait_for_timeout(6000 if wx == "rain" else 3000)
            pg.locator(".stage").screenshot(path=f"sky2-{scene}-{tm}-{wx}.png")
            print(scene, tm, wx, "|", pg.text_content("#sky")[:150])
    print("errors:", errs[:4]); br.close()
