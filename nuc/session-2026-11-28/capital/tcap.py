"""tcap.py - T1101 (2026-11-28): test the Capital District live build and the rebuilt Vegas page from ./livetest.

Chromium at phone width and WebKit as an iPhone 13. Checks: no page or console errors, the week has events and
picks, the news tab has stories, "Museums and learning" lists places and its filters change the count, and no
horizontal scroll. Vegas is only checked for loading cleanly with the new template.

    python tcap.py LIVETEST_DIR     (serves LIVETEST_DIR on 127.0.0.1:18779)
"""
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

root = sys.argv[1]
srv = subprocess.Popen([sys.executable, "-m", "http.server", "18779", "-d", root],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.2)
errs, fails = [], []


def check(ok: bool, what: str) -> None:
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        fails.append(what)


try:
    with sync_playwright() as p:
        for name, bt, dev in (("chromium", p.chromium, None), ("webkit", p.webkit, p.devices["iPhone 13"])):
            b = bt.launch()
            ctx = b.new_context(**(dict(dev) if dev else {"viewport": {"width": 360, "height": 800}}))
            pg = ctx.new_page()
            pg.on("pageerror", lambda e, n=name: errs.append(f"{n}: {e}"))
            pg.on("console", lambda m, n=name: m.type == "error" and errs.append(f"{n} console: {m.text}"))
            print(name, "capital")
            pg.goto("http://127.0.0.1:18779/capital/")
            pg.wait_for_selector("#tickets .ticket", timeout=15000)
            check(not pg.is_hidden("#weekly"), "weekly list shown: " + pg.inner_text("#range"))
            check(pg.locator("#calsec").is_visible(), "calendar buttons shown")
            news = pg.locator("#tabs [data-sec=news]")
            check(news.count() == 1, "news tab present")
            if news.count():
                news.click()
                check(pg.locator("#olist .ev").count() > 0, f"news stories: {pg.locator('#olist .ev').count()}")
            pg.click("#e-kind [data-k=learn]")
            c0 = pg.inner_text("#ecount")
            check("museums and places to learn" in c0 and pg.locator("#elist .ev").count() > 0, "learn list: " + c0)
            check(pg.locator("#e-learn").is_visible() and not pg.locator("#e-chill").is_visible(), "learn filters only")
            pg.click("#e-learn [data-k=museum]")
            c1 = pg.inner_text("#ecount")
            check(c1 != c0, "museum filter: " + c1)
            pg.click("#e-learn [data-k=free]")
            c2 = pg.inner_text("#ecount")
            check(pg.locator("#elist .flag", has_text="Free").count() > 0, "free filter shows Free flags: " + c2)
            pg.click("#eclear")
            pg.click("#e-kind [data-k=chill]")
            check("parks and spots" in pg.inner_text("#ecount"), "chill still works: " + pg.inner_text("#ecount"))
            wide = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(wide <= 0, f"no sideways scroll ({wide}px)")
            pg.screenshot(path=f"{root}/../cap-{name}.png", full_page=False)
            print(name, "vegas")
            pg.goto("http://127.0.0.1:18779/vegas/")
            pg.wait_for_selector("#tickets .ticket", timeout=15000)
            check(pg.locator("#e-kind [data-k=learn]").count() == 1, "vegas has the learn kind (0 until Monday pull)")
            b.close()
finally:
    srv.terminate()
print("errors:", errs or "none")
print("FAILED:" if fails or errs else "ALL OK", fails)
sys.exit(1 if fails or errs else 0)
