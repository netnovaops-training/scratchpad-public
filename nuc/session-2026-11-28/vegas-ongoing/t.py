"""Smoke test for the Always-on section of tour/vegas (T1092, 2026-11-28)."""
import subprocess, sys, time
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "18777", "-d", "site"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
errs = []
try:
    with sync_playwright() as p:
        for name, bt in (("chromium", p.chromium), ("webkit", p.webkit)):
            b = bt.launch(); pg = b.new_page(viewport={"width": 375, "height": 800})
            pg.on("pageerror", lambda e: errs.append(f"{name}: {e}"))
            pg.goto("http://127.0.0.1:18777/index.html"); pg.wait_for_selector("#olist .ev")
            out = {}
            for sec in ("shows", "new", "vets", "season", "black", "news"):
                pg.click(f'#otabs button[data-sec="{sec}"]')
                out[sec] = pg.locator("#olist .ev").count()
            pg.click('#otabs button[data-sec="news"]'); pg.wait_for_selector("#olist h3")
            heads = pg.locator("#olist h3").all_inner_texts()
            print(name, "news groups", heads)
            pg.screenshot(path=f"news-{name}.png")
            pg.click('#otabs button[data-sec="shows"]')
            soon = pg.locator("#olist .soon").count()
            pg.click('#otabs button[data-sec="season"]')
            badges = pg.locator("#olist .badge").all_inner_texts()
            sw = pg.evaluate("[document.documentElement.scrollWidth, innerWidth]")
            print(name, out, "soon", soon, "badges", badges[:5], "scroll", sw, pg.locator("#osub").inner_text()[-60:])
            pg.locator("#always").scroll_into_view_if_needed(); pg.screenshot(path=f"shot-{name}.png", full_page=False)
            b.close()
finally:
    srv.terminate()
print("errors:", errs or "none")
