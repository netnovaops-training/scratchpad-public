"""12-19 live captions: relax living.html + /home ?eclipse=lunar -> "A lunar eclipse begins"; relax full page (index,
scene in iframe): screen.js w35 loaded, frame exposes Living.note, a feed weather change shows NO caption there (the
old-TV #osd covers weather). Signed in."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
NOTE = "() => { const n = document.querySelector('.lnote'); return n && [n.textContent, +getComputedStyle(n).opacity]; }"
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = br.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    sign_in(pg)
    for name, u in (("relax", "https://relax.example.com/living.html?time=night&wx=clear&eclipse=lunar"),
                    ("home", "https://example.com/home/?eclipse=lunar")):
        pg.goto(u, wait_until="networkidle"); pg.wait_for_timeout(6000); print(name, pg.evaluate(NOTE))
        pg.screenshot(path=f"D:/scratchpad/nuc/session-2026-12-19/notes/live-{name}.png")
    pg.goto("https://relax.example.com/", wait_until="networkidle"); pg.wait_for_timeout(8000)
    print("relax index screen.js", pg.evaluate("[...document.scripts].map(s => s.src).filter(s => /screen.js/.test(s))"))
    fr = next((f for f in pg.frames if "living.html" in f.url), None)
    if fr:
        print("frame note hook", fr.evaluate("typeof (window.Living && Living.note)"))
        fr.evaluate("() => { gardenSky.setWeather('sun', 5); setTimeout(() => gardenSky.setWeather('rain', 8), 500); }")
        pg.wait_for_timeout(5000); print("relax weather caption (want none)", fr.evaluate(NOTE))
    else: print("no living frame", [f.url for f in pg.frames])
    print("pageerrors", errs)
