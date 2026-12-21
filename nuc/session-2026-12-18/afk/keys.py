"""AFK 12-18: + / - move music only; < / > move brightness only (localStorage before/after each key)."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:8598/?k=2"); pg.wait_for_timeout(3000); pg.click("#start"); pg.wait_for_timeout(800)
    st = lambda: pg.evaluate("(() => { const s = JSON.parse(localStorage.getItem('screen.v1') || '{}'); return [s.mVol, s.bri]; })()")
    pg.mouse.click(5, 5); print("start [music, bri]", st())
    for k in ("+", "-", ">", "<", "."):
        pg.keyboard.press(k); pg.wait_for_timeout(200); print("after", k, st())
    b.close()
