"""Screenshot the Ask Hermes box of a ticket at 360 and 390 wide."""
import sys
from playwright.sync_api import sync_playwright
tag = sys.argv[1]
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for w in (360, 390):
        p = b.new_page(viewport={"width": w, "height": 844})
        p.goto("http://127.0.0.1:8770/#t/1165"); p.wait_for_timeout(2500)
        p.query_selector(".askbox").screenshot(path=f"ask-{tag}-{w}.png"); p.close()
    b.close()
