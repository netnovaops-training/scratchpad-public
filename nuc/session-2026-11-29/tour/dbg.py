import subprocess, sys, time
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8799", "-d", "sbx"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(); errs = []
        pg.on("console", lambda m: errs.append(m.type + ": " + m.text)); pg.on("pageerror", lambda e: errs.append("PAGEERR " + str(e)))
        pg.goto("http://127.0.0.1:8799/capital/"); pg.wait_for_timeout(2000); pg.focus("#t-week"); [pg.keyboard.press("ArrowRight") for _ in range(3)]; pg.wait_for_timeout(2000); print(pg.evaluate("document.activeElement.id"))
        print(errs[:8]); print(pg.evaluate("location.hash"), pg.text_content("#s-load"), pg.is_visible("#p-support"), pg.evaluate("document.querySelectorAll('[role=tab]').length"))
        b.close()
finally: srv.terminate()
