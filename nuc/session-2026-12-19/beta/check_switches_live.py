"""12-20 switches live: relax + /home with no ?off= (all on, as before) and with ?off=jet,mirror-live,catpaws.
Prints loaded versions, Living.off, page errors; saves shots. Signed in, real GPU."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/beta/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []; js = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("response", lambda r: js.append(r.url.split("/")[-1].split("?v=")[-1][-3:] + ":" + r.url.split("/")[-1].split("?")[0]) if "/living" in r.url and ".js" in r.url else None)
    sign_in(pg)
    for name, url in (("relax", "https://relax.example.com/living.html?time=evening&wx=breeze"),
                      ("home", "https://example.com/home/?time=evening&wx=breeze")):
        for q in ("", "&off=jet,mirror-live,catpaws"):
            js.clear(); pg.goto(url + q, wait_until="networkidle"); pg.wait_for_timeout(12000)
            off = pg.evaluate("() => [...((window.Living && window.Living.off) || [])].join(',')")
            print(name, q or "(all on)", "off=", off, sorted(set(js)))
            pg.screenshot(path=f"{OUT}switches-live-{name}-{'off' if q else 'on'}.png")
    print("pageerrors", errs)
