"""Part 13 check: open tickets 951 (no page) and 581 (page) on the live app via tunnel, Pictures tab, screenshot."""
import subprocess, time
from playwright.sync_api import sync_playwright
email = subprocess.run(["ssh", "server@100.64.0.10", "grep -m1 '^ADMIN = ' ~/learning-src/todo_api.py | cut -d'\"' -f2"],
                       capture_output=True, text=True).stdout.strip()
tun = subprocess.Popen(["ssh", "-N", "-L", "8791:127.0.0.1:8788", "server@100.64.0.10"]); time.sleep(3)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for theme in ("dark", "light"):
            p = b.new_page(viewport={"width": 412, "height": 900}, color_scheme=theme, extra_http_headers={"X-Auth-Email": email})
            p.route("**/tickets/**", lambda r: r.continue_(url=r.request.url.replace("/tickets/", "/", 1)))
            errs = []; p.on("pageerror", lambda e: errs.append(str(e)[:150]))
            for tid in (581, 1080):
                p.goto(f"http://127.0.0.1:8791/#t/{tid}"); p.wait_for_timeout(3500)
                p.click("#tab-s"); p.wait_for_timeout(800)
                print(tid, theme, "tab:", p.inner_text("#tab-s").replace("\n", " "), "| card:", p.locator(".evcard").count())
                p.locator("#tp-s").screenshot(path=f"card-{tid}-{theme}.png")
            print("errors:", errs)
            p.close()
finally:
    tun.terminate()
