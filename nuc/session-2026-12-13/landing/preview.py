"""2026-12-13: screenshot the NEW root page before it goes live: real site, but / and landing.css come from ./new/.
Usage: python preview.py PREFIX. Also prints console errors (CSP etc.) and horizontal overflow per viewport."""
import sys, pathlib
from playwright.sync_api import sync_playwright
pre, here = sys.argv[1], pathlib.Path(__file__).parent / "new"
def route(r):
    u = r.request.url.split("?")[0]
    if u == "https://example.com/":
        return r.fulfill(body=(here / "index.html").read_text(encoding="utf-8"), content_type="text/html; charset=utf-8",
                         headers={"content-security-policy": "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'"})
    if u.endswith("/landing/landing.css"):
        return r.fulfill(body=(here / "landing.css").read_text(encoding="utf-8"), content_type="text/css")
    r.continue_()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, vp in (("desktop", {"width": 1280, "height": 800}), ("phone", {"width": 390, "height": 844})):
        p = b.new_page(viewport=vp, color_scheme="dark", device_scale_factor=1)
        errs = []; p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        p.route("https://example.com/**", route)
        p.goto("https://example.com/", wait_until="networkidle")
        ov = p.evaluate("document.documentElement.scrollWidth > innerWidth")
        p.screenshot(path=f"{pre}-{name}.png", full_page=True)
        print(name, "overflow" if ov else "no-overflow", "errors:", errs or "none")
        p.close()
    b.close()
