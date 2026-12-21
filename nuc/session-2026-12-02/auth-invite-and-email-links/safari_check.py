"""Safari-engine check of the live invite page (2026-12-02): Playwright WebKit with the iPhone 15 profile.

GET only (a GET never spends an invite). Reports status, JS errors, whether WebAuthn exists in this
WebKit build, what the page tells the visitor, and saves a phone-size screenshot.
"""
import sys

from playwright.sync_api import sync_playwright

url, shot = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    b = p.webkit.launch()
    ctx = b.new_context(**p.devices["iPhone 15"])
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    r = page.goto(url)
    page.wait_for_timeout(2000)
    print("status:", r.status, "| engine: WebKit", b.version)
    print("invite form shown:", page.locator("#pk-invite").is_visible())
    print("WebAuthn in this build:", page.evaluate("!!window.PublicKeyCredential"))
    print("page message:", (page.locator("#pk-msg").inner_text() if page.locator("#pk-msg").count() else "").strip()[:160])
    print("JS errors:", errors or "none")
    page.screenshot(path=shot, full_page=True)
    b.close()
