"""12-20 dragonfly depth live: relax + /home load living.js w39 with depthS, no page errors. Signed in, real GPU."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/bugs/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    js = []
    pg.on("response", lambda r: js.append((r.url.split("/")[-1], r.status)) if "living.js" in r.url else None)
    sign_in(pg)
    for name, url in (("relax-inner", "https://relax.example.com/living.html?time=day&wx=clear"),
                      ("home", "https://example.com/home/?time=day&wx=clear")):
        js.clear(); pg.goto(url, wait_until="networkidle"); pg.wait_for_timeout(12000)
        print(name, js)
        pg.screenshot(path=f"{OUT}dragonfly-live-{name}.png")
    for u in ("https://relax.example.com/living/living.js?v=20261220w39", "https://example.com/wall/living/living.js?v=20261220w39"):
        r = pg.request.get(u); print(u.split(".com")[0][-12:], r.status, "depthS" in r.text())
    print("pageerrors", errs)
