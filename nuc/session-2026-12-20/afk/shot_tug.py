"""12-20 afk: hurricane water (bricks?), branch lean and ivy-pad tug: live relax (old) vs beta (patch_wind_tug)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk/"
WX = sys.argv[1] if len(sys.argv) > 1 else "hurricane"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); msgs = []
    pg.on("console", lambda m: msgs.append(m.text[:200]) if m.type in ("warning", "error") and "cloudflareinsights" not in m.text else None)
    pg.on("pageerror", lambda e: msgs.append(str(e)[:200])); sign_in(pg)
    for t, url in (("old", f"https://relax.example.com/living.html?time=day&wx={WX}"),
                   ("new", f"https://example.com/home/ivy-beta/app/beta.html?add=hang&time=day&wx={WX}")):
        pg.goto(url, wait_until="load"); pg.wait_for_timeout(8000)
        pg.evaluate("() => { const s = window.gardenSky; if (s) Object.assign(s, {wind: 1, tw: 1, gale: 1, tg: 1, rain: 1, tr: 1, cloud: .9, tc: .9}); }")
        for _ in range(90):
            if (pg.evaluate("() => window.gardenSky ? window.gardenSky.wind : 0") or 0) > .97: break
            pg.wait_for_timeout(1000)
        pg.wait_for_timeout(2000)
        print(t, "wind", pg.evaluate("() => window.gardenSky && [window.gardenSky.wind, window.gardenSky.gale]"))
        print(t, "branch transforms", pg.evaluate("() => [...document.querySelectorAll('.hang-branch, .hang-branch > .hang-item')].slice(0,6).map(e => e.style.transform)"))
        pg.screenshot(path=f"{OUT}tug-{t}-a.png"); pg.wait_for_timeout(700); pg.screenshot(path=f"{OUT}tug-{t}-b.png")
        a, c = Image.open(f"{OUT}tug-{t}-a.png").convert("L"), Image.open(f"{OUT}tug-{t}-b.png").convert("L")
        d = ImageChops.difference(a, c).point(lambda v: 255 if v > 18 else 0)
        print(t, "changed px top-branch zone", sum(d.crop((0, 0, 1600, 250)).histogram()[255:]), "pond zone", sum(d.crop((400, 600, 1400, 900)).histogram()[255:]))
        Image.open(f"{OUT}tug-{t}-a.png").crop((360, 380, 1360, 710)).save(f"{OUT}tug-water-{t}.png")
    A, C = Image.open(f"{OUT}tug-water-old.png"), Image.open(f"{OUT}tug-water-new.png")
    s = Image.new("RGB", (A.width, A.height * 2)); s.paste(A, (0, 0)); s.paste(C, (0, A.height)); s.save(f"{OUT}tug-water-compare.png")
    print("console", msgs)
