"""12-20 water marks live: relax (night, lanterns forced) + /home (day): versions loaded, ring counts by kind, errors."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []; js = set()
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("response", lambda r: js.add(r.url.split("/")[-2] + "/" + r.url.split("/")[-1][-22:]) if ("living.js" in r.url or "addon.js" in r.url) else None)
    sign_in(pg)
    for name, url in (("relax-day", "https://relax.example.com/living.html?time=day&wx=calm"),
):
        js.clear(); pg.goto(url, wait_until="load"); pg.wait_for_timeout(15000)
        seen = []
        for _ in range(12):
            seen.append(pg.evaluate("() => { const r = (window.living && window.living.rings) || []; return [r.filter(x => x.o).length, r.filter(x => x.m === 22 && x.v === .18).length]; }")); pg.wait_for_timeout(500)
        print(name, sorted(js), "rings [dragonfly, lantern]:", seen)
        pg.screenshot(path=f"{OUT}marks-live-{name}.png")
    print("pageerrors", errs)
