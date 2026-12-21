"""12-20 beta: dragonflies with depth (far = small, near = big) vs ?off=dragonfly-depth. Signed in, real GPU.
Takes 3 shots 4 s apart per mode so the bugs are caught in different places."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/bugs/"
BASE = "https://example.com/home/ivy-beta/app/beta.html?time=day&wx=clear"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    sign_in(pg)
    for tag, q in (("depth", ""), ("flat", "&off=dragonfly-depth")):
        pg.goto(BASE + q, wait_until="networkidle"); pg.wait_for_timeout(8000)
        print(tag, "off=", pg.evaluate("() => [...(window.Living && window.Living.off || [])].join(',')"))
        for i in range(3):
            pg.screenshot(path=f"{OUT}dragonfly-{tag}-{i}.png"); pg.wait_for_timeout(4000)
    print("pageerrors", errs)
