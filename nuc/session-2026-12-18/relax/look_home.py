"""12-18: /home signed in shows the Relax shortcut; gallery /screen/ signed in lands on relax."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1400, "height": 900})
    if not sign_in(pg): sys.exit("sign-in failed")
    pg.goto("https://example.com/home/?r=1"); pg.wait_for_timeout(4000)
    l = pg.locator("a[href='https://relax.example.com/']"); print("home link", l.count(), l.first.is_visible() if l.count() else None)
    pg.screenshot(path="home-relax.png", clip={"x": 0, "y": 0, "width": 1400, "height": 300})
    pg.goto("https://gallery.example.com/screen/"); pg.wait_for_timeout(2000); print("screen ->", pg.url)
    b.close()
