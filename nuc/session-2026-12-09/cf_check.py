"""Signed-in check for Cloudflare rewrites (ticket P2-NET-cloudflare-rewrites-my-pages-analytics-beacon), 12-10.
Counts the analytics beacon and email-obfuscation markers in the raw HTML of signed-in pages. Prints counts only."""
import sys

sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright  # noqa: E402
from ticket_shot import sign_in  # noqa: E402

PAGES = ["https://example.com/home/", "https://example.com/code/rust__common__src__people_rs.html",
         "https://drop.example.com/", "https://example.com/todo/"]
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context().new_page()
    print("sign in:", sign_in(pg))
    for u in PAGES:
        r = pg.request.get(u)
        t = r.text()
        print(f"{r.status} beacon={t.count('cloudflareinsights')} cfemail={t.count('__cf_email__') + t.count('email-protection')} {u}")
    b.close()
