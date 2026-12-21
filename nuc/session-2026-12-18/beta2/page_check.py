"""12-19: the approval page itself (not just the app) at phone size, signed in: the app iframe must load (Jason's phone
showed "This content is blocked": /home CSP had no frame-src), console errors, screenshot."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 412, "height": 900}, device_scale_factor=1)
    errs = []; pg.on("console", lambda m: m.type == "error" and "cloudflareinsights" not in m.text and errs.append(m.text))
    sign_in(pg); pg.goto("https://example.com/home/ivy-beta/", wait_until="networkidle"); pg.wait_for_timeout(8000)
    fr = [f for f in pg.frames if "beta.html" in f.url]
    print("frame:", bool(fr), "stage in frame:", fr[0].evaluate("() => !!document.querySelector('.stage .pic')") if fr else None)
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-18/beta2/page-phone.jpg", quality=80, full_page=True)
    print("errors:", errs); b.close()
