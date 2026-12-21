"""12-18: live /home after the seasons deploy, desk + phone, signed in (report pictures)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for vp, tag in (({"width": 1440, "height": 900}, "desk"), ({"width": 390, "height": 844}, "phone")):
        ctx = b.new_context(viewport=vp, device_scale_factor=2); pg = ctx.new_page(); sign_in(pg)
        pg.goto("https://example.com/home/", wait_until="load"); pg.wait_for_timeout(7000)
        pg.screenshot(path=f"home-live-{tag}.png", full_page=True); ctx.close()
    b.close()
