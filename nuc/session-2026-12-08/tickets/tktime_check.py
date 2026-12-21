"""Shot of the Tickets app list with the 12-09 time filter: Filter sheet open, then 'Last 7 days' + 'Recently updated'."""
import subprocess, sys, time
from playwright.sync_api import sync_playwright

email = subprocess.run(["ssh", "server@100.64.0.10", "cd ~/learning-src && python3 -c 'import todo_api;print(todo_api.ADMIN)'"],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.strip()   # held in memory only
tun = subprocess.Popen(["ssh", "-N", "-L", "8931:127.0.0.1:8788", "server@100.64.0.10"], stdin=subprocess.DEVNULL)
time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 390, "height": 844}, extra_http_headers={"X-Auth-Email": email})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:8931/beta/index.html"); pg.wait_for_timeout(4000)
        pg.evaluate("localStorage.removeItem('tickets-filters')"); pg.reload(); pg.wait_for_timeout(4000)
        before = pg.locator("#count").inner_text()
        pg.click("#filterb"); pg.wait_for_timeout(400)
        pg.click("button[data-when=week]"); pg.select_option("#sort", "upd"); pg.wait_for_timeout(400)
        pg.screenshot(path="C:/tmp/tk-time-sheet.png")
        pg.click("button[data-done]"); pg.wait_for_timeout(500)
        after = pg.locator("#count").inner_text()
        first = pg.locator(".card").first.inner_text()[:160].replace("\n", " | ")
        pg.screenshot(path="C:/tmp/tk-time-list.png")
        print("before:", before, "| after:", after, "| filter btn:", pg.locator("#filterb").inner_text().replace("\n", " "))
        print("first card:", first)
        print("errors:", errs)
        b.close()
finally:
    tun.terminate()
