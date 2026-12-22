"""Click-through of the appointment follow-up on Find (12-21): search, see ❌/🟡, tap ⭐ We went, 4 stars, note, Save.
Signs in like ticket_shot.py (CRAWL_* from Pass via pass-cli run, never printed). Saves 3 PNGs to ./shots."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
OUT = "D:/scratchpad/nuc/session-2026-12-21/msdee-pdf/ui/shots/"
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 823}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    assert sign_in(pg), "sign-in failed"
    pg.goto("https://msdee.example.com/find", wait_until="load")
    pg.fill("#findq", "cbt-i coach"); pg.keyboard.press("Enter")
    pg.wait_for_selector(".follow", timeout=20000)
    card = pg.locator(".hit", has=pg.locator(".follow")).first
    print("TEXT1:", card.locator(".follow").inner_text())
    card.screenshot(path=OUT + "visit-1-past.png")
    card.locator("[data-visit=went]").click()
    pg.wait_for_selector(".rate")
    print("viewer open?", pg.locator("#viewer[open]").count())
    card.locator("[data-star='4']").click()
    card.locator(".vnote").fill("TEST 12-21 nice staff")
    card.screenshot(path=OUT + "visit-2-stars.png")
    card.locator("[data-vsave]").click()
    pg.wait_for_selector(".follow .yes", timeout=10000)
    print("TEXT2:", card.locator(".follow").inner_text())
    card.locator("[data-visit=confirmed]").count() and None
    pg.reload(wait_until="load"); pg.fill("#findq", "cbt-i coach"); pg.keyboard.press("Enter")
    pg.wait_for_selector(".follow", timeout=20000)
    card = pg.locator(".hit", has=pg.locator(".follow")).first
    card.locator("[data-visit=confirmed]").click()
    pg.wait_for_timeout(1500)
    pg.reload(wait_until="load"); pg.fill("#findq", "cbt-i coach"); pg.keyboard.press("Enter")
    pg.wait_for_selector(".follow", timeout=20000)
    card = pg.locator(".hit", has=pg.locator(".follow")).first
    print("TEXT3:", card.locator(".follow").inner_text())
    card.screenshot(path=OUT + "visit-3-done.png")
    b.close()
