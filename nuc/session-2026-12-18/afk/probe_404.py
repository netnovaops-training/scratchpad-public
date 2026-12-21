"""12-18: which URL 404s on live /home after the seasons deploy."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page()
    bad = []; pg.on("response", lambda r: r.status >= 400 and bad.append((r.status, r.url[:120])))
    sign_in(pg); pg.goto("https://example.com/home/?g-pal=summer", wait_until="load"); pg.wait_for_timeout(6000)
    print(bad); b.close()
