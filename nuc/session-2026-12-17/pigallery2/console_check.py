"""Open the gallery signed in (house sign-in via ticket_shot.sign_in) and print console errors + final URL. 2026-12-17."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
import ticket_shot

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    msgs = []
    pg.on("console", lambda m: msgs.append(f"{m.type}: {m.text[:200]}"))
    pg.on("response", lambda r: msgs.append(f"HTTP {r.status} {r.url[:120]}") if r.status >= 400 else None)
    ticket_shot.sign_in(pg)
    pg.goto("https://gallery.example.com/", wait_until="networkidle", timeout=45000)
    pg.wait_for_timeout(3000)
    pg.get_by_text("Login with House sign-in").click()
    pg.wait_for_timeout(9000)
    print("URL", pg.url)
    for m in msgs[:25]:
        print(m)
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-17/pigallery2/check.png")
    pg.goto("https://example.com/auth/logout", timeout=20000)
    b.close()
