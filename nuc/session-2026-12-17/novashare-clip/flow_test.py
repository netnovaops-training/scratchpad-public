"""Signed-in flow test of Auto (clipboard permission granted): offer appears, turn-off shows steps. No link is sent."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
import ticket_shot
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1)
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin="https://drop.example.com")
    pg = ctx.new_page()
    ticket_shot.sign_in(pg)
    pg.goto("https://drop.example.com/"); pg.wait_for_timeout(2000)
    pg.evaluate("navigator.clipboard.writeText('look https://www.youtube.com/watch?v=jNQXAC9IVRw ok')")
    pg.click(".clip-btn"); pg.click("text=Turn on Auto"); pg.wait_for_timeout(800)
    print("button:", pg.inner_text(".clip-btn"))
    print("offer:", pg.inner_text(".clip-panel").replace("\n", " | "))
    pg.screenshot(path="offer.png", clip=pg.locator("#f3").bounding_box())
    pg.click("text=Not now")
    pg.reload(); pg.wait_for_timeout(2000)
    print("after reload, same link offered again?", pg.is_visible(".clip-panel"))
    pg.click(".clip-btn"); pg.wait_for_timeout(500)
    print("off:", pg.inner_text(".clip-panel").replace("\n", " | "))
    pg.screenshot(path="off.png", clip=pg.locator("#f3").bounding_box())
    b.close()
