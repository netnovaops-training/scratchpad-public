"""Open the local harness, list console errors and failed requests, screenshot list + one ticket (phone width)."""
import sys
from playwright.sync_api import sync_playwright
tid = sys.argv[1] if len(sys.argv) > 1 else "1092"
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
    errs, bad = [], []
    p.on("console", lambda m: m.type in ("error", "warning") and errs.append(m.text[:200]))
    p.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:200]))
    p.on("response", lambda r: r.status >= 400 and bad.append(f"{r.status} {r.url[:120]}"))
    p.goto("http://127.0.0.1:8770/"); p.wait_for_timeout(2500)
    p.screenshot(path="list.png", full_page=False)
    p.goto(f"http://127.0.0.1:8770/#t/{tid}"); p.wait_for_timeout(2500)
    p.screenshot(path=f"t{tid}.png", full_page=False)
    print("console:", errs[:15]); print("http>=400:", bad[:15]); print("url:", p.url)
    b.close()
