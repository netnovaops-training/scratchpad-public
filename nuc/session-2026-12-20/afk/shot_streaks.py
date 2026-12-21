"""12-20 afk: windy evening water, live relax (old shader) vs beta (direction + streak fix); console warnings too."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
from PIL import Image
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); msgs = []
    pg.on("console", lambda m: msgs.append(m.text[:160]) if m.type in ("warning", "error") and "cloudflareinsights" not in m.text else None)
    pg.on("pageerror", lambda e: msgs.append(str(e)[:160])); sign_in(pg)
    for t, url in (("old", "https://relax.example.com/living.html?time=evening&wx=wind"),
                   ("new", "https://example.com/home/ivy-beta/app/beta.html?add=&time=evening&wx=wind")):
        pg.goto(url, wait_until="load"); pg.wait_for_timeout(8000)
        for _ in range(90):
            if (pg.evaluate("() => window.gardenSky ? window.gardenSky.wind : 0") or 0) > .97: break
            pg.wait_for_timeout(1000)
        pg.wait_for_timeout(2000)
        print(t, "wind", pg.evaluate("() => window.gardenSky && [window.gardenSky.wind, window.gardenSky.tw]"))
        pg.screenshot(path=f"{OUT}streak-{t}.png", clip={"x": 360, "y": 380, "width": 1000, "height": 330})
    a, c = Image.open(f"{OUT}streak-old.png"), Image.open(f"{OUT}streak-new.png")
    s = Image.new("RGB", (a.width, a.height * 2)); s.paste(a, (0, 0)); s.paste(c, (0, a.height)); s.save(f"{OUT}streak-compare.png")
    print("console", msgs)
