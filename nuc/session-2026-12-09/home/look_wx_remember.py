"""12-09: /home weather "Locate me" + remember, signed in, phone size, located in Las Vegas."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
import ticket_shot as ts
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-09/home/"
def card(pg): return pg.locator(".card").first
def say(label, pg):
    print(label, "|", card(pg).inner_text()[:150].replace("\n", " / ").encode("ascii", "replace").decode())
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 823}, device_scale_factor=2, is_mobile=True, has_touch=True,
                        color_scheme="dark", geolocation={"latitude": 36.17, "longitude": -115.14})
    pg = ctx.new_page()
    print("signed in:", ts.sign_in(pg))
    pg.goto("https://example.com/home/", wait_until="load", timeout=45000); pg.wait_for_timeout(5000)
    say("1 first visit", pg)
    ctx.grant_permissions(["geolocation"])
    card(pg).get_by_role("button", name="Locate me").click(); pg.wait_for_timeout(6000)
    say("2 after Locate me", pg); card(pg).screenshot(path=OUT + "wx-vegas.png")
    ctx.clear_permissions()
    pg.reload(wait_until="load"); pg.wait_for_timeout(6000)
    say("3 reload, location off", pg); card(pg).screenshot(path=OUT + "wx-remembered.png")
    card(pg).get_by_role("button", name="Forget").click(); pg.wait_for_timeout(5000)
    say("4 after Forget", pg)
    b.close()
