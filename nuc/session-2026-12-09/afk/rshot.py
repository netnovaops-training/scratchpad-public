"""Render r.html (sample Security section) light and dark to r-<tag>-<mode>.png."""
import sys
from playwright.sync_api import sync_playwright
tag = sys.argv[1]
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 580, "height": 760}, device_scale_factor=1)
    for m in ("light", "nova"):
        p.goto("file:///D:/scratchpad/nuc/session-2026-12-09/afk/r.html#" + m); p.reload(); p.wait_for_timeout(300)
        p.screenshot(path=f"r-{tag}-{m}.png", clip={"x": 0, "y": 160, "width": 580, "height": 330})
    b.close()
