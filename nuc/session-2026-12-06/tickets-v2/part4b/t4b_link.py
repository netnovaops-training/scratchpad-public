"""t4b_link.py - the /todo/progress dialog shows "Open case" pointing at /todo/t/<ID>, and following it loads the case
view. Live files pulled into ./h beforehand; local http.server, Chromium + WebKit at 390 px."""
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

srv = subprocess.Popen([sys.executable, "-m", "http.server", "8797", "--bind", "127.0.0.1", "-d", "h"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
fails = 0
try:
    with sync_playwright() as p:
        for eng in ("chromium", "webkit"):
            b = getattr(p, eng).launch()
            pg = b.new_page(viewport={"width": 390, "height": 844})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("http://127.0.0.1:8797/todo/progress/")
            pg.wait_for_selector("#tb tr:not(.gap) button")
            pg.fill("#q", "1099")
            time.sleep(.5)
            pg.click("#tb tr:not(.gap) button")
            pg.wait_for_selector("#dlg[open]")
            href, hidden = pg.get_attribute("#dcase", "href"), pg.evaluate("document.getElementById('dcase').hidden")
            pg.click("#dcase")
            pg.wait_for_selector("[role=tab]")
            title = pg.text_content("#title")
            ok = href == "/todo/t/1099" and not hidden and title.startswith("Ticket system v2") and not errs
            fails += not ok
            print("PASS" if ok else "FAIL", eng, href, hidden, title[:30], errs)
            b.close()
finally:
    srv.terminate()
print("ALL PASS" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
