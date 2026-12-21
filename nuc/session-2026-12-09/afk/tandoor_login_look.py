"""12-09: what does Tandoor 2.7.9's own login page offer? Talks to the PC's Tandoor directly (not via the NUC gate)."""
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--host-resolver-rules=MAP tandoor.home.example.net 100.64.0.13"])
    pg = b.new_context(ignore_https_errors=True, viewport={"width": 412, "height": 823}).new_page()
    pg.goto("https://tandoor.home.example.net/account/login", wait_until="networkidle", timeout=45000)
    print("FINAL", pg.url, "|", pg.title())
    print(pg.inner_text("body")[:400].replace("\n", " / "))
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-09/afk/tandoor-login.png")
    b.close()
