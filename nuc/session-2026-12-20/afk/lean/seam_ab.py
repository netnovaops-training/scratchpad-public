"""12-20 lean A/B: per hanging element, total angle (CSS rotate + transform) sampled 20/s for 8 s, old vs new addon,
calm (wind 0) and gale (wind 1). Prints min/max/mean angle and the biggest frame-to-frame step (jump check).
Usage: motion_ab.py <old block file> <new block file>"""
import sys, json
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
old, new = open(sys.argv[1], encoding="utf-8").read(), open(sys.argv[2], encoding="utf-8").read()
SAMPLE = """(secs) => new Promise(ok => { const els = [...document.querySelectorAll('.addon-hang .hang-branch, .addon-hang .hang-branch > .hang-item')];
  const ang = e => { const c = getComputedStyle(e); let a = parseFloat(c.rotate) || 0; if (c.transform && c.transform !== 'none') { const m = new DOMMatrix(c.transform); a += Math.atan2(m.b, m.a) * 180 / Math.PI; } return a; };
  const S = els.map(() => []); const end = performance.now() + secs * 1000;
  (function f() { els.forEach((e, i) => S[i].push(ang(e))); if (performance.now() < end) setTimeout(f, 50); else ok(S.map(a => [Math.min(...a), Math.max(...a), a.reduce((x, y) => x + y, 0) / a.length, Math.max(...a.slice(1).map((v, j) => Math.abs(v - a[j])))])); })(); })"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    for label, swap in (("old", False), ("new", True)):  # seam run: 25 s gale
        pg = b.new_page(viewport={"width": 1600, "height": 900}); sign_in(pg)
        if swap: pg.route(lambda u: "hang/addon.js?" in u, lambda r: (lambda resp: r.fulfill(response=resp, body=resp.text().replace(old, new)))(r.fetch()))
        pg.goto("https://example.com/home", wait_until="load"); pg.wait_for_timeout(10000)
        for wx, w in (("gale25", 1),):
            pg.evaluate(f"() => {{ const s = window.gardenSky; Object.assign(s, {{wind: {w}, tw: {w}, gale: {w}, tg: {w}}}); }}"); pg.wait_for_timeout(6000)
            r = pg.evaluate(SAMPLE, 25)
            print(label, wx, " | ".join(f"{a:+.1f}..{b:+.1f} m{m:+.1f} j{j:.2f}" for a, b, m, j in r[:8]))
        pg.close()
