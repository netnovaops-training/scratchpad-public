import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(viewport={"width": 390, "height": 900}); p = c.new_page(); sign_in(p)
    errs = []; p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto("https://example.com/tickets/done"); p.wait_for_selector("#list li")
    n = lambda: p.locator("#list li").count()
    a = n(); p.click("#more"); p.wait_for_timeout(1500); m = n()
    p.fill("#q", "docker"); p.wait_for_timeout(1200); s = n()
    p.fill("#q", ""); p.select_option("#o", "random"); p.wait_for_timeout(1200)
    r1 = p.locator("#list li").first.inner_text(); btn = p.locator("#more").inner_text()
    p.click("#more"); p.wait_for_timeout(1200); r2 = p.locator("#list li").first.inner_text()
    print(f"first {a}, after Show more {m}, search docker {s}, random {n()} button '{btn}', reshuffled {r1 != r2}, errors {errs}")
    p.screenshot(path="C:/tmp/tix/done-random.png"); b.close()
