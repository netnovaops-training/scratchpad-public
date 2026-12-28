"""check_live.py - signed-in check of the Novashare icon + bigger mark (2026-12-21).

Opens drop.example.com at Pixel size signed in (ticket_shot.sign_in), saves a screenshot, reports console
errors, the mark's size, and fetches /favicon.ico, /icon-192.png and /icon.svg (status, type, bytes).
"""
import sys

sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright  # noqa: E402

import ticket_shot  # noqa: E402

OUT = "D:/scratchpad/nuc/session-2026-12-21/novashare-icon/"
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 915}, device_scale_factor=1)
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    ticket_shot.sign_in(pg)
    pg.goto("https://drop.example.com/", wait_until="networkidle")
    pg.wait_for_timeout(1500)
    box = pg.locator("video.mark").first.bounding_box()
    print("mark box:", box)
    pg.screenshot(path=OUT + "live-drop-bigmark.png")
    for path in ("/favicon.ico", "/icon-192.png", "/icon.svg"):
        r = ctx.request.get("https://drop.example.com" + path)
        print(path, r.status, r.headers.get("content-type"), len(r.body()))
    print("console errors:", errs)
    b.close()
