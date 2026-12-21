"""End-to-end sign-out test (ticket P1-SEC-sign-out-broken-get-auth-signout), 2026-12-09.
Sign in on example.com, open Abyss (gets its own subdomain cookie through the bridge), then sign out with the
real Sign out button at /auth/signout, then load Abyss again in the same browser: it must send us to sign-in.
Run: pass-cli run --env-file .../crawl.refs -- python signout_e2e.py   (prints PASS/FAIL lines, no cookies or values)."""
import sys

sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright  # noqa: E402
from ticket_shot import sign_in  # noqa: E402

ABYSS = "https://abyss.example.com/album/"
ok = True
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context().new_page()
    print("sign in:", "PASS" if sign_in(pg) else "FAIL")
    pg.goto(ABYSS, timeout=45000, wait_until="domcontentloaded")
    pg.wait_for_timeout(3000)
    before = pg.url
    print("abyss signed in:", before, "PASS" if "abyss." in before and "/auth" not in before else "FAIL")
    pg.goto("https://example.com/auth/signout", wait_until="domcontentloaded")
    btn = pg.locator("form button, form input[type=submit]").first
    print("signout page has a button:", "PASS" if btn.count() else "FAIL")
    btn.click()
    pg.wait_for_timeout(3000)
    print("after button:", pg.url)
    r = pg.goto("https://example.com/home/", wait_until="domcontentloaded")
    print("main /home after:", pg.url, "PASS" if "/auth" in pg.url else "FAIL")
    pg.goto(ABYSS, timeout=45000, wait_until="domcontentloaded")
    pg.wait_for_timeout(3000)
    after = pg.url
    good = "/auth" in after or "abyss." not in after
    print("abyss after sign-out:", after, "PASS" if good else "FAIL")
    b.close()
