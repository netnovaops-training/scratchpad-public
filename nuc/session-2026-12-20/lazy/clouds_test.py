"""Live relax with the lazy living-clouds.js swapped in (route). Counts cloud pictures fetched at start, then forces
evening + partly cloudy and checks the sunset cloud is fetched and drawn. Same for the old file as a baseline."""
import os, sys
from playwright.sync_api import sync_playwright
D = os.path.dirname(os.path.abspath(__file__)); NEW = os.path.join(D, "living-clouds.js")
CL = "performance.getEntriesByType('resource').filter(e=>e.name.includes('/clouds/')).map(e=>e.name.split('/clouds/')[1].split('?')[0])"
def run(pw, new):
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    if new: pg.route("**/living/living-clouds.js*", lambda r: r.fulfill(path=NEW, content_type="text/javascript"))
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(3000); pg.click("#start"); pg.wait_for_timeout(8000)
    fr = [f for f in pg.frames if "living.html" in f.url][0]
    start = fr.evaluate(CL)
    info = fr.evaluate("({w: document.body.dataset.weather, t: document.body.dataset.time})")
    fr.evaluate("document.body.dataset.weather='partly'; document.body.dataset.time='evening'")
    pg.wait_for_timeout(1500)
    fr.evaluate("Living.clouds && 0")
    after = fr.evaluate(CL)
    tag = "new" if new else "old"
    pg.wait_for_timeout(25000); pg.screenshot(path=os.path.join(D, f"clouds_{tag}_evening.png"))
    print(tag, "scene", info, "| at start:", len(start), sorted(start), "| after evening+partly:", sorted(set(after) - set(start)), "| errors", errs[:3])
    b.close()
with sync_playwright() as pw:
    run(pw, False); run(pw, True)
