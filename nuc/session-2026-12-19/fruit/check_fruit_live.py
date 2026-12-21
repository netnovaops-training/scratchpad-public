"""12-19 fruit live: /home and relax load the patched hang add-on (w37), storm drops work with ?fall=1, no page errors."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
ST = """() => { const r = performance.getEntriesByType('resource').filter(e => /hang\\/addon\\.js/.test(e.name)).map(e => e.name.split('?')[1]);
  const doc = document.querySelector('#outside') ? document.querySelector('#outside').contentDocument : document;
  return { addon: r, items: doc.querySelectorAll('.hang-item').length, ripe: doc.querySelectorAll('canvas.hang-item').length, falls: doc.querySelectorAll('.hang-fall').length }; }"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    sign_in(pg)
    for name, url in (("relax", "https://relax.example.com/living.html?xmas=0&fruit=1&fall=1"),
                      ("home", "https://example.com/home/?xmas=0&fruit=1&fall=1")):
        pg.goto(url, wait_until="networkidle"); pg.wait_for_timeout(12000)
        print(name, pg.evaluate(ST)); pg.screenshot(path=f"D:/scratchpad/nuc/session-2026-12-19/fruit/live-{name}.png")
    print("pageerrors", errs)
