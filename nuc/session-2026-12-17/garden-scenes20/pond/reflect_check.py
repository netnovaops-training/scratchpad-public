"""12-17 reflection check: ivy pond at sunny afternoon / evening / night (back-of-pond live sky mirror, ivy sheen,
bank caustics) -> reflect-<time>.png, plus the frog hop mid-air with its live reflection -> reflect-hop.png."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1200, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); warn = []
    pg.on("console", lambda m: "WebGL effects" in m.text and warn.append(m.text[:300]))
    pg.goto("http://127.0.0.1:8731/index.html?scene=ivy-pond"); pg.wait_for_timeout(2500)
    pg.click("button[data-k=weather][data-v=partly]")
    for tm in ("day", "evening", "night"):
        pg.click(f"button[data-k=time][data-v={tm}]"); pg.wait_for_timeout(9000)
        pg.locator(".stage").screenshot(path=f"reflect-{tm}.png")
    pg.click("button[data-k=time][data-v=day]"); pg.wait_for_timeout(8000)
    pg.evaluate("""() => { const m = living.scene.moments.find(x => x.id === 'gator');
      living.story({ story: [{ show: 'frogs', fade: .2 }, { wait: .6 }, Object.assign({}, m.story.find(s => s.hop), { secs: 3 }), { wait: 1 }] }); }""")
    pg.wait_for_timeout(1900)
    b = pg.locator(".stage").bounding_box()
    pg.screenshot(path="reflect-hop.png", clip={"x": b["x"] + b["width"] * .78, "y": b["y"] + b["height"] * .6, "width": b["width"] * .22, "height": b["height"] * .25})
    print("errors:", errs, "shader:", warn); br.close()
