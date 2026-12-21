"""e2e_invite_browser.py (2026-12-20): open a throwaway invite in headless Chromium with a virtual passkey device
(CDP WebAuthn), create the passkey, and report where the page lands. The invite code is read from the NUC over ssh
into memory only and never printed. Run: py -3.14 e2e_invite_browser.py [screenshot.png]
"""
import subprocess, sys
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

code = subprocess.run(["ssh", "server@100.64.0.10", "cat /tmp/e2e-invite-code"], capture_output=True,
                      text=True, check=True).stdout.strip()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    page = b.new_page()
    cdp = page.context.new_cdp_session(page)
    cdp.send("WebAuthn.enable")
    cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {
        "protocol": "ctap2", "transport": "internal", "hasResidentKey": True, "hasUserVerification": True,
        "isUserVerified": True, "automaticPresenceSimulation": True}})
    page.goto("https://example.com/auth/invite?c=" + code)
    print("invite page heading:", page.locator("h1").first.inner_text())
    print("address line shown:", page.get_by_text("example.com/home").count() > 0)
    page.locator("#pk-invite button[type=submit]").click()
    try:
        page.wait_for_url(lambda u: "/auth/invite" not in u, timeout=30000)
    except Exception:
        print("still on invite page; message:", page.locator("#pk-msg").inner_text())
    u = urlparse(page.url)
    print("landed on:", u.netloc + u.path)
    page.screenshot(path=sys.argv[1] if len(sys.argv) > 1 else "e2e-landed.png")
    b.close()
