"""12-19 moon + eclipses on the beta: night (moon position, glow), ?eclipse=lunar at totality, ?eclipse=solar at totality
(stage dimmed, stars), crops around the moon / sun, 0 errors. Signed in, real GPU."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/moon/"
ST = """() => { const s = window.gardenSky, st = document.querySelector('.stage');
  return { moon: s.moonPos && Object.fromEntries(Object.entries(s.moonPos).map(([k, v]) => [k, +v.toFixed(3)])),
    sun: s.sunPos && +s.sunPos.a.toFixed(3), lunar: s.lunar, solar: s.solar, filter: st.style.filter }; }"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" and "cloudflareinsights" not in m.text else None)
    sign_in(pg)
    for name, q, wait in (("night", "time=night&wx=clear", 8), ("evening", "time=evening&wx=clear", 8),
                          ("lunar", "time=night&wx=clear&eclipse=lunar", 42), ("solar", "time=day&wx=clear&eclipse=solar", 42)):
        pg.goto("https://example.com/home/ivy-beta/app/beta.html?" + q, wait_until="networkidle")
        pg.wait_for_timeout(wait * 1000)
        print(name, pg.evaluate(ST)); pg.screenshot(path=OUT + f"shot-{name}.png")
    print("errors", errs)
