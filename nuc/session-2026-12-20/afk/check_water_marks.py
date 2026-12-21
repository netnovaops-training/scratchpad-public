"""12-20 beta: lantern rings (night, lanterns on) and dragonfly skim rings (day). Samples window.living.rings for 12 s
(count + biggest ring radius), takes shots. Signed in, real GPU."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk/"
B = "https://example.com/home/ivy-beta/app/beta.html"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200])); sign_in(pg)
    for tag, q in (("day", "?add=&time=day&wx=calm"),):
        pg.goto(B + q, wait_until="load"); pg.wait_for_timeout(14000)
        seen = []
        for i in range(24):
            seen.append(pg.evaluate("() => { const r = (window.living && window.living.rings) || []; return [r.length, r.filter(x => x.m === 20 && x.o).length, r.filter(x => x.m === 22).length]; }"))
            if i in (6, 14): pg.screenshot(path=f"{OUT}marks-{tag}-{i}.png")
            pg.wait_for_timeout(500)
        print(tag, "rings [all, dragonfly-skim, lantern]:", seen)
    print("pageerrors", errs)
