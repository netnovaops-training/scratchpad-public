"""12-18 relax page: is the Cast button always there? Open the menu, screenshot, click it (headless: no Cast API -> note)."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 800})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("https://relax.example.com/"); pg.wait_for_timeout(5000)
    print("buttons:", pg.locator(".castBtn").count())
    for sel in ("#start", "button:has-text('Start')"):
        if pg.locator(sel).count() and pg.locator(sel).first.is_visible(): pg.locator(sel).first.click(); break
    pg.wait_for_timeout(2500); pg.mouse.move(640, 400); pg.wait_for_timeout(800)
    vis = [pg.locator(".castBtn").nth(i).is_visible() for i in range(pg.locator(".castBtn").count())]
    print("visible:", vis)
    v = [i for i, x in enumerate(vis) if x]
    if v:
        pg.locator(".castBtn").nth(v[0]).click(); pg.wait_for_timeout(300)
        print("note:", pg.locator(".castNote").nth(v[0]).inner_text())
    pg.screenshot(path="castbtn.png")
    print("errors:", errs[:3]); b.close()
