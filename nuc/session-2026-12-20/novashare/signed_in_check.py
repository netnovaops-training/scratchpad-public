"""Signed-in check of Novashare after the web-page refusal deploy: page loads, no CSP/Trusted Types console errors."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
import ticket_shot

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    ticket_shot.sign_in(pg)
    r = pg.goto("https://drop.example.com/", wait_until="networkidle")
    print("status", r.status, "url", pg.url.split("?")[0], "title", pg.title())
    bad = [e for e in errs if "Content Security" in e or "TrustedHTML" in e or "Trusted Type" in e]
    print("console errors", len(errs), "csp/tt", len(bad))
    for e in errs[:5]:
        print(" -", e[:160])
    b.close()
