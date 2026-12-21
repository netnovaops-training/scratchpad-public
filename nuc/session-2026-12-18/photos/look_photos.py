"""12-18 signed-in look at drop.example.com/photos (Jason-only photo library). Run with crawl.refs:
pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- py -3.14 -u look_photos.py"""
import sys
from playwright.sync_api import sync_playwright
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1400, "height": 900}, device_scale_factor=2)
    errs = []; pg.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" else None)
    if not sign_in(pg): sys.exit("sign-in failed")
    pg.goto("https://drop.example.com/photos"); pg.wait_for_timeout(9000)
    print("status:", pg.locator("#status").inner_text()[:120])
    print("cards:", pg.locator(".card").count(), "senders:", pg.locator("#who option").all_inner_texts())
    pg.screenshot(path="photos-page.png")
    pg.locator(".card input").first.check(); pg.wait_for_timeout(300)
    print("bar visible:", pg.locator("#bar").is_visible(), pg.locator("#count").inner_text())
    pg.screenshot(path="photos-selected.png")
    print("errors:", errs[:5])
    b.close()
