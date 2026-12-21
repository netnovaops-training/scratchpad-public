import subprocess, sys, time
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8931", "--bind", "127.0.0.1", "-d", "C:/tmp/homedbg"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1366, "height": 900}, color_scheme="dark")
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto("http://127.0.0.1:8931/index.html"); pg.wait_for_timeout(3500)
        pg.locator("#apps-sec").scroll_into_view_if_needed(); pg.wait_for_timeout(800)
        a = lambda: pg.evaluate("getComputedStyle(document.querySelector('.apps > li')).animationName")
        print("on:", a(), pg.locator("#motion-btn").inner_text())
        pg.click("#motion-btn"); pg.wait_for_timeout(200)
        pg.evaluate("document.querySelectorAll('a.app')[3].setAttribute('href', '#off')")
        pg.locator("a.app").nth(3).click(); pg.wait_for_timeout(80)
        print("off:", a(), pg.locator("#motion-btn").inner_text(), "pressed", pg.get_attribute("#motion-btn", "aria-pressed"), "eclipse layers", pg.locator(".eclipse").count(), pg.url.split("/")[-1])
        pg.reload(); pg.wait_for_timeout(2500); print("after reload:", pg.locator("#motion-btn").inner_text())
        pg.click("#motion-btn"); pg.wait_for_timeout(200); print("back on:", pg.locator("#motion-btn").inner_text())
        pg.locator("#apps-sec .sec-h").screenshot(path="C:/tmp/motion-btn.png")
        print("errors", errs); b.close()
finally:
    srv.terminate()
