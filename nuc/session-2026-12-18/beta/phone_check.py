"""12-18 Jason "the tree is in the sky": beta scene at phone and desktop sizes, to see if sprites drift off the photo."""
from playwright.sync_api import sync_playwright
U = "http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time=day&wx=clear"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for name, vp in (("phone", {"width": 390, "height": 844}), ("phone-land", {"width": 844, "height": 390}), ("desk", {"width": 1440, "height": 900})):
        pg = b.new_page(viewport=vp, device_scale_factor=1); pg.goto(U); pg.wait_for_timeout(9000)
        r = pg.evaluate("""() => { const q = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [s, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height), getComputedStyle(e).objectFit || ''] };
          return [q('.lyr'), q('.pic'), q('.base'), q('.pic img'), q('canvas.lyr')] }""")
        print(name, r); pg.screenshot(path=f"check-{name}.jpg", quality=80)
    b.close()
