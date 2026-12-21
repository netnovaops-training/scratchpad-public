"""12-20 afk: treetop strip, before.html vs beta.html, windy day, for a seam check."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200])); sign_in(pg)
    for t in ("before", "beta"):
        pg.goto(f"https://example.com/home/ivy-beta/app/{t}.html?time=day&wx=wind", wait_until="load"); pg.wait_for_timeout(12000)
        pg.screenshot(path=f"D:/scratchpad/nuc/session-2026-12-20/afk/sway-{t}.png", clip={"x": 165, "y": 0, "width": 1270, "height": 330})
    print("errors", errs)
