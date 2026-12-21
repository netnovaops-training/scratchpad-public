"""12-09 afk: the /home Up next card, signed in, phone size, dark + light; then click the first item."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
import ticket_shot as ts
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-09/afk/"
with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme in ("dark", "light"):
        ctx = b.new_context(viewport={"width": 412, "height": 823}, device_scale_factor=2, is_mobile=True, color_scheme=scheme)
        pg = ctx.new_page(); ts.sign_in(pg)
        pg.goto("https://example.com/home/", wait_until="load"); pg.wait_for_timeout(4000)
        card = pg.locator(".card", has=pg.get_by_text("Up next", exact=True)).first
        card.scroll_into_view_if_needed(); card.screenshot(path=OUT + f"upnext-{scheme}.png")
        if scheme == "dark":
            card.locator("a").first.click(); pg.wait_for_timeout(4000)
            print("after click:", pg.url, "|", (pg.locator("h1").first.inner_text() if pg.locator("h1").count() else "")[:80])
        ctx.close()
    b.close()
