"""12-17 check the progress map at phone width: boxes drawn, done part plays in place, no console errors."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 412, "height": 900}, device_scale_factor=2)
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:8731/index.html"); pg.wait_for_selector("#pmap .pb")
    boxes = pg.eval_on_selector_all("#pmap .pb", "e => e.map(x => x.className + ' ' + x.textContent + (x.disabled ? ' off' : ''))")
    print("boxes:", boxes)
    print("bars:", pg.locator(".pc .bar").count(), "play buttons:", pg.locator(".pc .play").count())
    pg.locator("#pmap .pb.done").first.click(); pg.wait_for_timeout(1500)
    print("inplace video:", pg.locator("video.inplace").count(), pg.text_content("#pnow"))
    pg.locator("#pmap").screenshot(path="map-check.png")
    pg.locator(".progress").screenshot(path="map-check-full.png")
    print("errors:", errs); b.close()
