"""12-09 afk: failed requests on the signed-out sign-in page."""
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.on("requestfailed", lambda r: print("FAILED", r.failure, r.url[:120]))
    pg.on("response", lambda r: r.status >= 400 and print(r.status, r.url[:120]))
    pg.goto("https://example.com/auth/", wait_until="load"); pg.wait_for_timeout(5000)
    b.close()
