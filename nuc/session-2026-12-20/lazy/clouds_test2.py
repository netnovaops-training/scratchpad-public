"""Scene page directly at evening + clear, old vs lazy living-clouds.js: which cloud pictures load, and a screenshot."""
import os
from playwright.sync_api import sync_playwright
D = os.path.dirname(os.path.abspath(__file__)); NEW = os.path.join(D, "living-clouds.js")
CL = "performance.getEntriesByType('resource').filter(e=>e.name.includes('/clouds/')).map(e=>e.name.split('/clouds/')[1].split('?')[0]).sort()"
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for new in (False, True):
        for t in ("evening", "noon"):
            pg = b.new_page(viewport={"width": 1440, "height": 810}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            if new: pg.route("**/living/living-clouds.js*", lambda r: r.fulfill(path=NEW, content_type="text/javascript"))
            pg.goto(f"https://relax.example.com/living.html?scene=ivy-pond&time={t}&wx=clear", wait_until="load"); pg.wait_for_timeout(30000)
            tag = ("new" if new else "old") + "_" + t
            pg.screenshot(path=os.path.join(D, f"clouds_{tag}.png"))
            print(tag, pg.evaluate("document.getElementById('scene').dataset.time"), pg.evaluate(CL), "errors", errs[:2]); pg.close()
    b.close()
