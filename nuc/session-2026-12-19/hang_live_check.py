"""12-19: signed-in check that the hang add-on runs live: relax ivy-pond (day + night) and /home; 0 page errors."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:140]))
    pg.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text[:120]))
    sign_in(pg)
    for q in ("scene=ivy-pond&time=day", "scene=ivy-pond&time=night"):
        pg.goto("https://relax.example.com/living.html?" + q, wait_until="networkidle"); pg.wait_for_timeout(7000)
        print("relax", q, "hang boxes", pg.locator(".addon-hang").count(), "imgs", pg.locator(".addon-hang img").count(),
              "bulbs", pg.locator(".addon-hang img[src*=xmas]").count())
        pg.screenshot(path=OUT + f"hang-live-{q.split('=')[-1]}.jpg", type="jpeg", quality=70)
    pg.goto("https://example.com/home/", wait_until="networkidle"); pg.wait_for_timeout(8000)
    print("home scene", pg.evaluate("window.gardenScene && window.gardenScene.id"), "hang", pg.locator(".addon-hang").count(),
          "garden.js", pg.evaluate("[...document.scripts].map(s=>s.src).filter(s=>s.includes('garden.js')).join()"))
    pg.screenshot(path=OUT + "hang-live-home.jpg", type="jpeg", quality=70)
    print("errors", errs[:6]); b.close()
