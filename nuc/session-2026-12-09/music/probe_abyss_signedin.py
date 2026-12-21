import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_context(viewport={"width": 1280, "height": 900}).new_page()
    print("signed in:", sign_in(pg))
    r = pg.goto("https://abyss.example.com/", wait_until="load"); pg.wait_for_timeout(6000)
    print("status", r.status if r else None, "url", pg.url.split("?")[0])
    print("title", pg.title()); print(pg.inner_text("body")[:400].replace("\n", " | "))
    print("libOpen class:", pg.get_attribute("#libOpen", "class"))
    for u in ("/api/library/roots", "/api/library/find?q=x"):
        print(u, pg.evaluate(f"async () => (await fetch('{u}')).status"))
    pg.screenshot(path="D:/scratchpad/nuc/ticket-shots/music-share-0-probe.png")
