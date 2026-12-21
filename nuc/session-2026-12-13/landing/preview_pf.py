"""2026-12-13: screenshot the NEW portfolio template before rebuild: real site, /portfolio/ served from the template file.
Usage: python preview_pf.py TEMPLATE PREFIX"""
import sys
from playwright.sync_api import sync_playwright
tpl, pre = sys.argv[1], sys.argv[2]
def route(r):
    if r.request.url.split("?")[0] == "https://example.com/portfolio/":
        return r.fulfill(body=open(tpl, encoding="utf-8").read(), content_type="text/html; charset=utf-8",
            headers={"content-security-policy": "default-src 'none'; script-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline'; font-src 'self'"})
    r.continue_()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, vp in (("desktop", {"width": 1280, "height": 800}), ("phone", {"width": 390, "height": 844})):
        p = b.new_page(viewport=vp, color_scheme="dark", device_scale_factor=1)
        errs = []; p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        p.route("https://example.com/**", route)
        p.goto("https://example.com/portfolio/", wait_until="networkidle")
        ov = p.evaluate("document.documentElement.scrollWidth > innerWidth")
        fonts = p.evaluate("[...document.fonts].filter(f=>f.status==='loaded').map(f=>f.family).join(',')")
        p.screenshot(path=f"{pre}-{name}.png", full_page=True)
        print(name, "overflow" if ov else "no-overflow", "fonts:", fonts, "errors:", errs or "none")
        p.close()
    b.close()
