"""12-09: /home weather card signed in, three ways: no location allowed, location allowed, tap the button."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
import ticket_shot as ts
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-09/home/"
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, perms in (("no-location", []), ("location", ["geolocation"])):
        ctx = b.new_context(viewport={"width": 412, "height": 823}, device_scale_factor=2, is_mobile=True,
                            has_touch=True, color_scheme="dark", permissions=perms,
                            geolocation={"latitude": 40.71, "longitude": -74.0})
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        print(name, "signed in:", ts.sign_in(pg))
        pg.goto("https://example.com/home/", wait_until="load", timeout=45000)
        pg.wait_for_timeout(5000)
        card = pg.locator(".card").first
        print(" ", card.inner_text()[:160].replace("\n", " / "))
        card.screenshot(path=OUT + f"wx-{name}.png")
        if name == "no-location":
            ctx.grant_permissions(["geolocation"])
            btn = card.locator("button")
            print("  button:", btn.count() and btn.first.inner_text())
            if btn.count():
                btn.first.click(); pg.wait_for_timeout(5000)
                print("  after tap:", pg.locator(".card").first.inner_text()[:120].replace("\n", " / "))
                pg.locator(".card").first.screenshot(path=OUT + "wx-after-tap.png")
        print("  console errors:", errs[:3])
        ctx.close()
    b.close()
