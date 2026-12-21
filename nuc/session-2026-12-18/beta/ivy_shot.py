"""12-18 ivy sprites: beta scene at desktop, still frame + 2 s later (sway visible, seams must not open), console errors."""
from playwright.sync_api import sync_playwright
U = "http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time=day&wx=breezy"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]); pg = b.new_page(viewport={"width": 1440, "height": 900})
    err = []; pg.on("console", lambda m: m.type == "error" and err.append(m.text)); pg.on("pageerror", lambda e: err.append(str(e)))
    pg.goto(U); pg.wait_for_timeout(12000); pg.screenshot(path="ivy-a.jpg", quality=85); pg.wait_for_timeout(2000); pg.screenshot(path="ivy-b.jpg", quality=85)
    print("errors", err); b.close()
