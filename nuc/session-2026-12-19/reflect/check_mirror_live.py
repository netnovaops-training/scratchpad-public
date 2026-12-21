"""12-19 live: relax + /home load w38, mirror on, jet with ?plane=1, no frog moment, no page errors. Signed in."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/reflect/"
ST = """() => { const w = document.querySelector('#outside') ? document.querySelector('#outside').contentWindow : window, s = w.gardenSky, L = w.living;
  return { v: performance.getEntriesByType('resource').concat(w.performance.getEntriesByType('resource')).filter(e => /living-sky/.test(e.name)).map(e => e.name.split('?')[1]),
    mirror: s && s.mirror && s.mirror.map(v => +v.toFixed(3)), jets: s && s.life && s.life.jets.length, moments: L && L.scene.moments.map(m => m.id) }; }"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" and "living" in m.text else None)
    sign_in(pg)
    for name, url in (("relax", "https://relax.example.com/?plane=1"), ("relax-inner", "https://relax.example.com/living.html?plane=1"),
                      ("home", "https://example.com/home/?plane=1")):
        pg.goto(url, wait_until="networkidle"); pg.wait_for_timeout(15000)
        print(name, pg.evaluate(ST)); pg.screenshot(path=OUT + f"live-{name}.png")
    print("errors", errs)
