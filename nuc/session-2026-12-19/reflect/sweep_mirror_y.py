"""12-19 tune the mirror line: same day scene with ?mirror_y= values and the mirror off (the photo's own reflection)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/reflect/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); sign_in(pg)
    for tag in sys.argv[1:]:
        q = "mirror=0" if tag == "off" else "mirror_y=" + tag
        pg.goto("https://example.com/home/ivy-beta/app/beta.html?xmas=0&time=day&wx=clear&" + q, wait_until="networkidle"); pg.wait_for_timeout(8000)
        pg.screenshot(path=OUT + f"my-{tag}.png", clip={"x": 160, "y": 150, "width": 1280, "height": 560})
