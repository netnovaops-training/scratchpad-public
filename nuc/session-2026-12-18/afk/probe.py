"""AFK 12-18: load the relax preview (desktop + phone), list console errors, failed requests, bytes by type, screenshots."""
import sys, collections
from playwright.sync_api import sync_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8598/"
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, ctx in (("desk", dict(viewport={"width": 1440, "height": 900})), ("phone", pw.devices["Pixel 7"])):
        c = b.new_context(**ctx); pg = c.new_page(); errs, fails, size = [], [], collections.Counter()
        pg.on("console", lambda m: m.type in ("error", "warning") and errs.append(m.type + ": " + m.text[:160]))
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:160]))
        pg.on("requestfailed", lambda r: fails.append(r.url))
        def resp(r):
            try:
                if r.status >= 400: fails.append(f"{r.status} {r.url}")
                size[r.request.resource_type] += int(r.headers.get("content-length") or 0)
            except Exception: pass
        pg.on("response", resp)
        pg.goto(BASE, wait_until="load"); pg.wait_for_timeout(12000)
        pg.screenshot(path=f"{name}-home.png")
        print(name, "errors:", errs[:12]); print(name, "fails:", fails[:12]); print(name, "bytes:", dict(size))
        print(name, "title/lang:", pg.title(), pg.evaluate("document.documentElement.lang"))
        c.close()
    b.close()
