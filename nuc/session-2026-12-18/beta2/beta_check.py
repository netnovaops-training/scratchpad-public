"""12-19 signed-in check of the rebuilt ivy beta: app with and without the hang add-on, day; console errors; pictures."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-18/beta2/"
U = "https://example.com/home/ivy-beta/app/beta.html?time=" + (sys.argv[1] if len(sys.argv) > 1 else "day") + "&wx=clear&add="
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 1020})
    errs = []; pg.on("console", lambda m: m.type == "error" and "cloudflareinsights" not in m.text and errs.append(m.text)); pg.on("pageerror", lambda e: errs.append(str(e)))
    sign_in(pg)
    for add in ("hang&hive=1", "hang&xmas=0&hive=1"):
        pg.goto(U + add, wait_until="networkidle"); pg.wait_for_timeout(5000); pg.screenshot(path=OUT + f"shot-{add.replace('&','-') or 'base'}.jpg", quality=85)
        print(pg.evaluate("[...document.querySelector('.stage').children].map(e => e.tagName + '.' + e.className + (e.children.length ? '[' + [...e.children].map(c => c.className).join(',') + ']' : '')).join(' | ')"))
        print(add or "base", "sprites:", pg.evaluate("document.querySelectorAll('.addon-hang img').length"))
    print("errors:", errs[:6]); b.close()
