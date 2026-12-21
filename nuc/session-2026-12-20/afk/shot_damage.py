"""12-20 afk: torn-head repair look, live relax (square inpaint) vs beta (cloned leaves), forced hurricane ~40 s."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
from PIL import Image
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); msgs = []
    pg.on("console", lambda m: msgs.append(m.text[:200]) if m.type in ("warning", "error") and "cloudflareinsights" not in m.text else None)
    pg.on("pageerror", lambda e: msgs.append(str(e)[:200])); sign_in(pg)
    for t, url in (("old", "https://relax.example.com/living.html?time=day&wx=hurricane"),
                   ("new", "https://example.com/home/ivy-beta/app/beta.html?add=&time=day&wx=wind")):
        pg.goto(url, wait_until="load"); pg.wait_for_timeout(8000)
        pg.evaluate("() => { const s = window.gardenSky; if (s) Object.assign(s, {wind: 1, tw: 1, gale: 1, tg: 1, rain: 0, tr: 0}); }")
        pg.wait_for_timeout(40000)
        print(t, "torn", pg.evaluate("() => { const d = window.living && window.living.fx && window.living.fx.dmg; return d ? [d.torn.length, d.heads.length] : null }"))
        pg.evaluate("() => { const s = window.gardenSky; Object.assign(s, {wind: 0, tw: 0, gale: 0, tg: 0}); }")
        pg.wait_for_timeout(6000)
        pg.screenshot(path=f"{OUT}dmg-{t}.png", clip={"x": 165, "y": 380, "width": 700, "height": 420})
    A, C = Image.open(f"{OUT}dmg-old.png"), Image.open(f"{OUT}dmg-new.png")
    s = Image.new("RGB", (A.width * 2, A.height)); s.paste(A, (0, 0)); s.paste(C, (A.width, 0)); s.save(f"{OUT}dmg-compare.png")
    print("console", msgs)
