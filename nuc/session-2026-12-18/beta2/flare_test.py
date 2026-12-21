"""12-19: force a hang branch over the sun (day) and confirm the add-on puts the lens streak back on top (flare canvas
pixels > 0), then move it away and confirm it fades (pixels back to 0)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 1020}); sign_in(pg)
    pg.goto("https://example.com/home/ivy-beta/app/beta.html?time=day&wx=clear&add=hang&xmas=0", wait_until="networkidle"); pg.wait_for_timeout(7000)
    px = """() => { const f = document.querySelector('.hang-flare'); const d = f.getContext('2d').getImageData(0, 0, f.width, f.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; return n; }"""
    print("before", pg.evaluate(px))
    pg.evaluate("""() => { const s = window.gardenSky.sunAt, band = document.querySelector('.skyx'), st = document.querySelector('.stage').getBoundingClientRect(),
        br = band.getBoundingClientRect(), b = document.querySelector('.hang-branch'); b.style.animation = 'none';
        // put the branch's densest middle over the sun: centre x on the sun, top so the sun is ~35% down the branch
        b.style.left = (br.left - st.left + s[0] * br.width) / st.width * 100 + '%';
        b.style.top = (br.top - st.top + s[1] * br.height - b.offsetHeight * .35) + 'px'; b._edge = null; }""")
    pg.wait_for_timeout(1500); print("covered", pg.evaluate(px)); pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-18/beta2/flare-covered.jpg", quality=85)
    pg.evaluate("() => { document.querySelector('.hang-branch').style.top = '-80%'; }"); pg.wait_for_timeout(2500); print("away", pg.evaluate(px))
    b.close()
