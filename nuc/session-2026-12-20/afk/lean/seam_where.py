"""12-20 lean seam debug: element 6, 25 s gale, steps > 2 deg with their times vs the rebuild log (new version only)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
old, new = open(sys.argv[1], encoding="utf-8").read(), open(sys.argv[2], encoding="utf-8").read()
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); sign_in(pg)
    pg.route(lambda u: "hang/addon.js?" in u, lambda r: (lambda resp: r.fulfill(response=resp, body=resp.text().replace(old, new)))(r.fetch()))
    pg.goto("https://example.com/home", wait_until="load"); pg.wait_for_timeout(10000)
    pg.evaluate("() => Object.assign(window.gardenSky, {wind: 1, tw: 1, gale: 1, tg: 1})"); pg.wait_for_timeout(6000)
    r = pg.evaluate("""() => new Promise(ok => { const e = [...document.querySelectorAll('.addon-hang .hang-branch, .addon-hang .hang-branch > .hang-item')][6];
      const out = []; const end = performance.now() + 25000;
      (function f() { out.push([Math.round(document.timeline.currentTime), parseFloat(getComputedStyle(e).rotate) || 0, window.gardenSky.wind, window.gardenSky.gale]); if (performance.now() < end) requestAnimationFrame(f); else ok({ out, lb: window.__lb }); })(); })""")
    o = r["out"]
    print("rebuilds", r["lb"][-12:])
    print("wind range", min(x[2] for x in o), max(x[2] for x in o), "gale", min(x[3] for x in o), max(x[3] for x in o))
    for a, b2 in zip(o, o[1:]):
        if abs(b2[1] - a[1]) > 1.2: print("step", a[0], b2[0], round(a[1], 2), round(b2[1], 2))
