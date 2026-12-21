"""12-20 beta: push one dragonfly-style ring (o: 1) at a known water spot and photograph it as it grows."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); sign_in(pg)
    pg.goto("https://example.com/home/ivy-beta/app/beta.html?add=&time=day&wx=calm", wait_until="load"); pg.wait_for_timeout(12000)
    pg.evaluate("() => window.living.rings.push({ x: .55, y: .5, r: 0, m: 20, v: .28, o: 1 })")
    for i, ms in enumerate((350, 400, 500)):
        pg.wait_for_timeout(ms); pg.screenshot(path=f"D:/scratchpad/nuc/session-2026-12-20/afk/ring-forced-{i}.png", clip={"x": 790, "y": 520, "width": 150, "height": 70})
