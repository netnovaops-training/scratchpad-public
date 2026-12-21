"""live_cards.py - 12-08 live check of the cards-only ticket main page through an ssh tunnel (owner header from the NUC,
held in memory, never printed). Checks: no List/Cards switch, All tab shows 40 cards + "Show more", click adds 40,
a card opens its ticket, no console errors. Run: py -3.14 live_cards.py"""
import subprocess
import time

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
admin = subprocess.run(["ssh", NUC, r'grep -oP "^ADMIN\s*=\s*\"\K[^\"]+" ~/learning-src/todo_api.py'],
                       capture_output=True, text=True, timeout=30).stdout.strip()
assert admin, "no owner address read"
tun = subprocess.Popen(["ssh", "-N", "-L", "18788:127.0.0.1:8788", NUC])
ok = True
try:
    time.sleep(3)
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": 412, "height": 880}, extra_http_headers={"X-Auth-Email": admin})
        pg.route("**/fonts.g*/**", lambda r: r.abort())
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
        pg.on("requestfailed", lambda r: errs.append(f"failed {r.url[:90]}") if "fonts.g" not in r.url else None)
        pg.goto("http://127.0.0.1:18788/beta/index.html")
        pg.wait_for_timeout(2500)

        def check(name, cond, info=""):
            global ok
            ok &= bool(cond)
            print("PASS" if cond else "FAIL", name, "" if cond else info)

        check("no List/Cards switch", pg.locator("[data-view]").count() == 0 and pg.locator(".row").count() == 0)
        pg.click("[data-tab=All]")
        pg.wait_for_timeout(500)
        n0 = pg.locator("#rows .card").count()
        check("All shows 40 cards + Show more", n0 == 40 and pg.locator("[data-more]").count() == 1, n0)
        pg.click("[data-more]")
        pg.wait_for_timeout(500)
        check("Show more adds 40", pg.locator("#rows .card").count() == 80, pg.locator("#rows .card").count())
        print("count line:", pg.inner_text("#count"), "| button:", pg.inner_text("[data-more]") if pg.locator("[data-more]").count() else "-")
        pg.locator("#rows .card").first.click()
        pg.wait_for_timeout(4000)
        print("after click:", pg.evaluate("location.hash"), pg.evaluate("document.querySelector('#tk').hidden"))
        check("card opens a ticket page", pg.evaluate("location.hash.startsWith('#t/') && !document.querySelector('#tk').hidden"))
        check("no console errors", not errs, errs[:3])
        br.close()
finally:
    tun.terminate()
print("ALL PASS" if ok else "SOME FAILED")
