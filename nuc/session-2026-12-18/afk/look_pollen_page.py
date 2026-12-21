"""AFK 12-18: with a saved location the relax page reads the new Open-Meteo fields, and the Outside frame gets data-pollen.
Uses a public test spot (New York), set in localStorage before load."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 720}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto("http://127.0.0.1:8598/"); pg.evaluate("localStorage.setItem('screen.v1', JSON.stringify({loc: {lat: 40.71, lon: -74.01, name: 'test'}}))")
    pg.reload(); pg.wait_for_timeout(9000)
    print("ScreenWX", pg.evaluate("window.ScreenWX()"), "corner:", pg.inner_text("#cond"))
    print("frame data-pollen:", pg.frame_locator("#outside").locator("#scene").get_attribute("data-pollen"))
    print("errors:", errs); b.close()
