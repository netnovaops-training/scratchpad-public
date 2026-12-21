"""Signed-in reachability of the SSO tool subdomains (ticket P1-SEC-phone-save-shortcut-sso-link-sends), 12-10.
Prints final URL, status and title only."""
import sys

sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright  # noqa: E402
from ticket_shot import sign_in  # noqa: E402

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context(ignore_https_errors=False).new_page()
    print("sign in:", sign_in(pg))
    for h in ("sandbox", "torrent", "grab", "drop"):
        try:
            r = pg.goto(f"https://{h}.example.com/", wait_until="domcontentloaded", timeout=30000)
            pg.wait_for_timeout(2500)
            print(h, r.status if r else None, pg.url.split("?")[0], "|", (pg.title() or "")[:50])
        except Exception as e:  # noqa: BLE001
            print(h, "ERROR", type(e).__name__)
    b.close()
