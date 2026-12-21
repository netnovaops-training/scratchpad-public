"""12-20 lean A/B probe: serve the WAAPI lean version of hang addon.js to the page (route), then report the wind,
how many transform animations run, and the hang element count. Usage: probe_lean.py [old file] [new file]"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
old, new = open(sys.argv[1], encoding="utf-8").read(), open(sys.argv[2], encoding="utf-8").read()
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); sign_in(pg); hit = []
    def fix(route):
        r = route.fetch(); body = r.text(); hit.append(old in body); route.fulfill(response=r, body=body.replace(old, new))
    pg.route(lambda u: "hang/addon.js?" in u, fix)
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto("https://example.com/home", wait_until="load"); pg.wait_for_timeout(12000)
    print("replaced", hit, "errors", errs)
    print(pg.evaluate("""() => { const s = window.gardenSky || {}; const a = document.getAnimations();
      const tr = a.filter(x => x.effect && x.effect.getKeyframes().some(k => k.transform));
      return { wind: s.wind, gale: s.gale, all: a.length, transformAnims: tr.length, running: tr.filter(x => x.playState === 'running').length,
        hang: document.querySelectorAll('.addon-hang .hang-branch, .addon-hang .hang-branch > .hang-item').length,
        sample: tr.slice(0, 2).map(x => [x.startTime, x.currentTime, x.effect.target.className]) }; }"""))
