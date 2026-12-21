"""12-19 signed-in Novashare check after the intake restart: page loads, no CSP / Trusted Types / page errors."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:140])); pg.on("pageerror", lambda e: errs.append(str(e)[:140]))
    sign_in(pg); r = pg.goto("https://drop.example.com/", wait_until="networkidle"); pg.wait_for_timeout(3000)
    print(r.status, pg.url[:60], "| title", pg.title(), "| errors", errs[:4])
    b.close()
