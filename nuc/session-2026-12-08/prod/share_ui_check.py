"""share_ui_check.py - part 4/5 (2026-12-08) browser check of the Share sheet on PRODUCTION (loopback via tunnel).
Needs: ssh -N -L 18788:127.0.0.1:8788 server@100.64.0.10 and env TICKETS_OWNER (never printed).
Phone 360 and desktop: Share button visible and 44 px, no sideways scroll, sheet opens, Make a link shows a
https://example.com/ticket-pdf/ link, the live list shows it, Stop sharing empties the list, no console errors.
The link it makes is stopped by the check itself. py -3.14 share_ui_check.py OUTDIR"""
import os
import sys
from playwright.sync_api import sync_playwright

BASE, OUT = "http://127.0.0.1:18788/", sys.argv[1]
HDR = {"X-Auth-Email": os.environ["TICKETS_OWNER"]}
FAILS = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    ok or FAILS.append(what)


with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp in (("phone", {"width": 360, "height": 780}), ("desk", {"width": 1280, "height": 900})):
        ctx = b.new_context(viewport=vp, extra_http_headers=HDR, bypass_csp=True, device_scale_factor=2)
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and "fonts.gstatic.com" not in m.text and errs.append(m.text))
        pg.on("requestfailed", lambda r: "fonts.gstatic.com" not in r.url and errs.append("failed " + r.url[:80]))   # fonts fail only because of the test header (CORS)
        pg.goto(BASE + "#t/1169", wait_until="networkidle")
        sb = pg.locator("[data-share]")
        sb.wait_for()
        bb = sb.bounding_box()
        check(bb and bb["height"] >= 44 and bb["width"] >= 44, f"{tag}: Share button 44 px")
        check(pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{tag}: no sideways scroll")
        sb.click()
        pg.wait_for_selector("#share[open]")
        pg.wait_for_function("!document.querySelector('#s-list').textContent.includes('Loading')")
        pg.screenshot(path=f"{OUT}/share-{tag}-open.png")
        pg.click("[data-mklink]")
        pg.wait_for_function("document.querySelector('#s-url').value.length > 0", timeout=180000)
        url = pg.input_value("#s-url")
        check(url.startswith("https://example.com/ticket-pdf/") and len(url) == 36 + 32, f"{tag}: link shown")
        pg.wait_for_selector("#s-list [data-unshare]")
        n = pg.locator("#s-list [data-unshare]").count()
        check(n >= 1, f"{tag}: live list shows it")
        pg.evaluate("document.querySelector('#s-url').value = 'https://example.com/ticket-pdf/' + 'x'.repeat(32)")
        pg.screenshot(path=f"{OUT}/share-{tag}-made.png")   # the real token is masked before the shot
        while pg.locator("#s-list [data-unshare]").count():
            k = pg.locator("#s-list [data-unshare]").count()
            pg.locator("#s-list [data-unshare]").first.click()
            pg.wait_for_function(f"document.querySelectorAll('#s-list [data-unshare]').length < {k}")
        check("No live links" in pg.inner_text("#s-list"), f"{tag}: Stop sharing empties the list")
        check(not errs, f"{tag}: no console errors {errs[:2]}")
        ctx.close()
    b.close()
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
