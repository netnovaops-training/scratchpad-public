"""Render r.html (speed graph check page) in light and dark (nova) mode to light.png / nova.png."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 580, "height": 600}, device_scale_factor=2)
    for m in ("light", "nova"):
        p.goto("file:///D:/scratchpad/nuc/session-2026-12-09/speed-graph/render/r.html#" + m)
        p.reload(); p.wait_for_timeout(300)
        p.screenshot(path="r-" + m + ".png", full_page=True)
    b.close()
