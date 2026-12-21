import subprocess, sys, time
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8933", "--bind", "127.0.0.1", "-d", "C:/tmp/homebeta/beta"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for scheme, t in (("dark", "deep-space"), ("dark", "grove"), ("light", "deep-space")):
            pg = b.new_page(viewport={"width": 1366, "height": 900}, color_scheme=scheme)
            pg.goto("http://127.0.0.1:8933/index.html"); pg.wait_for_timeout(1200)
            pg.click(f".tpill[data-t='{t}']"); pg.wait_for_timeout(600)
            print(t, scheme, "decos", pg.locator(".deco").count(), "planets", pg.locator(".deco .ring").count() // 2)
            el = pg.locator("#apps-sec"); el.scroll_into_view_if_needed(); pg.wait_for_timeout(400)
            pg.screenshot(path=f"C:/tmp/deco-{scheme}-{t}.png", full_page=True)
            pg.close()
        b.close()
finally:
    srv.terminate()
