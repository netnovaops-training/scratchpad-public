"""2026-12-13: screenshot a page (desktop + phone, dark + light). Usage: python shot.py URL PREFIX"""
import sys
from playwright.sync_api import sync_playwright
url, pre = sys.argv[1], sys.argv[2]
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, vp in (("desktop", {"width": 1280, "height": 800}), ("phone", {"width": 390, "height": 844})):
        for scheme in ("dark", "light"):
            p = b.new_page(viewport=vp, color_scheme=scheme, device_scale_factor=1)
            p.goto(url, wait_until="networkidle")
            p.screenshot(path=f"{pre}-{name}-{scheme}.png", full_page=True)
            p.close()
    b.close()
