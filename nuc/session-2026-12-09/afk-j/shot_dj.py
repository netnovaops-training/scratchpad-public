"""Ticket 1207 (afk run j): phone-width shot of the portfolio DJ section after the rebuild (public page)."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 390, "height": 844})
    p.goto("https://example.com/portfolio", wait_until="networkidle")
    el = p.locator("h2", has_text="live sound").first
    el.scroll_into_view_if_needed(); p.wait_for_timeout(800)
    sec = el.locator("xpath=ancestor::section[1]")
    (sec if sec.count() else el).screenshot(path="portfolio-dj-after.png")
    print("buttons in section:", sec.locator("a.btn, a.button, button").count() if sec.count() else "n/a")
    b.close()
