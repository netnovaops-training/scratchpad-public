"""AFK 12-18: brightness just above / below the strip-photo join (rows 206,209 | 215,218 of 900), stable first, then
each sky layer hidden in turn (restored after). Real time = night."""
from playwright.sync_api import sync_playwright
from PIL import Image
import io
def rows(pg):
    im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB"); out = []
    for y in (206, 209, 215, 218):
        px = [im.getpixel((x, y)) for x in range(560, 700, 4)]; out.append(round(sum(sum(p) for p in px) / len(px) / 3, 1))
    return out
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time=night&wx=clear"); pg.wait_for_timeout(20000)
    for _ in range(3): print("all", rows(pg)); pg.wait_for_timeout(1500)
    for sel in (".gll", ".glb", ".skyp", ".skyr", ".skyx", ".tint"):
        pg.evaluate(f"document.querySelectorAll('{sel}').forEach(e => e.style.visibility = 'hidden')"); pg.wait_for_timeout(600)
        print("no", sel, rows(pg))
        pg.evaluate(f"document.querySelectorAll('{sel}').forEach(e => e.style.visibility = '')"); pg.wait_for_timeout(600)
    print("join y:", pg.evaluate("document.querySelector('.pic').getBoundingClientRect().top"))
    b.close()
