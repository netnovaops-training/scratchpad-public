"""Screenshot the top of the list at phone widths (light + dark) for the header and search checks."""
import sys
from playwright.sync_api import sync_playwright
tag = sys.argv[1]
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for w in (360, 390):
        p = b.new_page(viewport={"width": w, "height": 330})
        p.goto("http://127.0.0.1:8770/"); p.wait_for_timeout(2500)
        p.screenshot(path=f"top-{tag}-{w}.png"); p.close()
    b.close()
