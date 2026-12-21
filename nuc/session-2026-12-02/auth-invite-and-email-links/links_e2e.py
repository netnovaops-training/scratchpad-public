"""Email sign-in link e2e against the SANDBOX auth (auth-links-test, tunnel on localhost:18113), 2026-12-02.

  step1 CODE EMAIL   invite page on a browser with NO passkey support -> email form -> link requested
  use URL            open an emailed link -> Sign in button -> whoami
  ask EMAIL          sign-in page -> "Email me a sign-in link" -> sent page
Prints results only.
"""
import sys

from playwright.sync_api import sync_playwright

BASE = "http://localhost:18113"
NO_PASSKEYS = "delete window.PublicKeyCredential;"

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(**p.devices["Pixel 7"])
    ctx.add_init_script(NO_PASSKEYS)
    page = ctx.new_page()
    step = sys.argv[1]
    if step == "step1":
        code, email = sys.argv[2], sys.argv[3]
        page.goto(f"{BASE}/invite?c={code}")
        print("passkey form hidden:", not page.locator("#pk-invite").is_visible(),
              "| email form shown:", page.locator("#pk-invite-email").is_visible())
        print("message:", page.locator("#pk-msg").inner_text())
        page.fill("#inv-email", email)
        with page.expect_response(lambda r: "invite/email" in r.url) as r:
            page.click("#pk-invite-email button")
        print("invite/email:", r.value.status, "| message:", page.locator("#pk-msg").inner_text()[:120])
    elif step == "use":
        url = sys.argv[2]
        r = page.goto(url)
        print("link page:", r.status, "| title:", page.locator("h1").inner_text())
        with page.expect_response(lambda r: r.url.rstrip("/").endswith("/link") and r.request.method == "POST") as r2:
            page.click("form[action=link] button")
        print("POST link:", r2.value.status, "| redirect to:", r2.value.headers.get("location"))
        who = page.request.get(f"{BASE}/whoami")
        print("whoami:", who.status, who.text()[:80])
        r3 = ctx.new_page().goto(url)
        page3 = ctx.pages[-1]
        with page3.expect_response(lambda r: r.request.method == "POST") as r4:
            page3.click("form[action=link] button")
        print("same link again:", r4.value.status)
    elif step == "ask":
        page.goto(f"{BASE}/")
        page.click("a[href^='link']")
        page.fill("#le", sys.argv[2])
        page.click("form[action='link/send'] button")
        print("after send:", page.locator("h1").inner_text())
    b.close()
