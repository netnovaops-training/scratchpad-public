"""12-19: signed-in check of the Jellyfin Live TV genre buttons (genre-bar.js): bar appears on Live TV, button
order matches groups.json, a button opens the channel list, a channel link opens its page; desktop + phone."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright

OUT = "D:/scratchpad/nuc/session-2026-12-19/jellyfin/"
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp in (("desk", {"width": 1280, "height": 800}), ("phone", {"width": 390, "height": 844})):
        pg = b.new_page(viewport=vp, device_scale_factor=1)
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:140]))
        sign_in(pg)
        pg.goto("https://media.example.com/", wait_until="networkidle")
        pg.wait_for_timeout(5000)
        pg.goto("https://media.example.com/web/#/livetv", wait_until="networkidle")
        pg.wait_for_timeout(5000)
        btns = pg.locator("#genre-bar button")
        n = btns.count()
        print(name, "url", pg.url[:70], "buttons", n, [btns.nth(i).inner_text() for i in range(min(n, 24))])
        pg.screenshot(path=OUT + f"genre-bar-{name}.jpg", type="jpeg", quality=75)
        if n:
            btns.nth(0).click()
            pg.wait_for_timeout(3500)
            items = pg.locator("#genre-dialog a")
            print(name, "dialog open", pg.locator("#genre-dialog[open]").count(), "title",
                  pg.locator("#genre-dialog h2").inner_text(), "channels", items.count(),
                  "first", items.first.inner_text().replace("\n", " | ")[:80] if items.count() else None,
                  "focused", pg.evaluate("document.activeElement && document.activeElement.tagName"))
            pg.screenshot(path=OUT + f"genre-dialog-{name}.jpg", type="jpeg", quality=75)
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(500)
            print(name, "escape closed", pg.locator("#genre-dialog[open]").count() == 0,
                  "focus back on button", pg.evaluate("document.activeElement && document.activeElement.closest('#genre-bar') !== null"))
            btns.nth(n - 1).click()
            pg.wait_for_timeout(3000)
            items = pg.locator("#genre-dialog a")
            print(name, "last group", pg.locator("#genre-dialog h2").inner_text(), items.count())
            if items.count():
                items.first.click()
                pg.wait_for_timeout(4000)
                print(name, "channel page", pg.url[:90], "| title", pg.title())
                pg.screenshot(path=OUT + f"genre-channel-{name}.jpg", type="jpeg", quality=75)
        print(name, "errors", errs[:4])
        pg.close()
    b.close()
