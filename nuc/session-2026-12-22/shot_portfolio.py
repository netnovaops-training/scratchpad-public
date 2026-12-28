import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    errs = []
    for name, vp in (("desk", {"width": 1280, "height": 900}), ("phone", {"width": 390, "height": 844})):
        pg = b.new_page(viewport=vp)
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto("https://example.com/portfolio/", wait_until="networkidle")
        pg.screenshot(path=f"portfolio-{name}.png", full_page=True)
        print(name, pg.evaluate("document.documentElement.scrollHeight"), pg.evaluate("document.documentElement.scrollWidth"))
    print("console errors:", [e[:100] for e in errs])
    b.close()
