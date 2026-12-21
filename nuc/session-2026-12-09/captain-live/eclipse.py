import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1366, "height": 900})
    sign_in(pg); pg.goto("https://example.com/home/"); pg.wait_for_timeout(3000)
    a = pg.locator("a.cp-card-link[href^='/']").first; href = a.get_attribute("href")
    a.evaluate("e => e.scrollIntoView({block:'center', behavior:'instant'})"); pg.wait_for_timeout(1500)
    a.click(); pg.wait_for_timeout(200); ecl = pg.locator(".eclipse").count(); pg.wait_for_timeout(1500)
    print("clicked", href, "eclipse layer", ecl, "now at", pg.url.split("?")[0])
    pg.goto("https://example.com/home/"); pg.wait_for_timeout(2500)
    pg.keyboard.press("Tab"); 
    for _ in range(40):
        f = pg.evaluate("() => document.activeElement.classList.contains('cp-card-link') && getComputedStyle(document.activeElement).outlineStyle")
        if f: break
        pg.keyboard.press("Tab")
    print("keyboard focus on a card, outline:", f)
    b.close()
