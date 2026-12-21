"""12-19 beta: rare-event captions (living-notes.js). ?eclipse=lunar -> "A lunar eclipse begins" then "Total lunar
eclipse"; a feed weather change (sky.setWeather sun -> rain) -> "Rain moving in". Prints caption text + opacity,
screenshots a caption at full strength (desktop + phone width), reduced-motion run, 0 errors. Signed in."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/notes/"
NOTE = "() => { const n = document.querySelector('.lnote'); return n && [n.textContent, +getComputedStyle(n).opacity, n.getBoundingClientRect().bottom | 0]; }"
B = "https://example.com/home/ivy-beta/app/beta.html?"
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    for tag, vp, rm in (("desk", {"width": 1600, "height": 900}, "no-preference"), ("phone", {"width": 390, "height": 844}, "reduce")):
        ctx = br.new_context(viewport=vp, reduced_motion=rm); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" and "ERR_NAME_NOT_RESOLVED" not in m.text else None)
        sign_in(pg)
        pg.goto(B + "time=night&wx=clear&eclipse=lunar", wait_until="networkidle")
        for t in (5, 33):
            pg.wait_for_timeout(max(0, t * 1000 - pg.evaluate("performance.now()")))
            print(tag, t, pg.evaluate(NOTE))
            if t == 5: pg.screenshot(path=OUT + f"note-{tag}.png")
        pg.goto(B + "time=day&wx=clear", wait_until="networkidle"); pg.wait_for_timeout(3000)
        pg.evaluate("() => { gardenSky.setWeather('sun', 5); setTimeout(() => gardenSky.setWeather('rain', 8), 500); }")
        pg.wait_for_timeout(5000); print(tag, "weather", pg.evaluate(NOTE))
        print(tag, "errors", errs); ctx.close()
