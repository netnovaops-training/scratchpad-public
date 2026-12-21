"""Big-ticket close check (12-09): the tickets app at desktop width, list + ticket 581 Pictures tab, page errors."""
import subprocess, time
from playwright.sync_api import sync_playwright
email = subprocess.run(["ssh", "server@100.64.0.10", "grep -m1 '^ADMIN = ' ~/learning-src/todo_api.py | cut -d'\"' -f2"],
                       capture_output=True, text=True).stdout.strip()
tun = subprocess.Popen(["ssh", "-N", "-L", "8792:127.0.0.1:8788", "server@100.64.0.10"]); time.sleep(3)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": 1366, "height": 900}, extra_http_headers={"X-Auth-Email": email})
        p.route("**/tickets/**", lambda r: r.continue_(url=r.request.url.replace("/tickets/", "/", 1)))
        errs = []; p.on("pageerror", lambda e: errs.append(str(e)[:150])); p.on("response", lambda r: r.status >= 400 and errs.append(f"{r.status} {r.url[-60:]}"))
        p.goto("http://127.0.0.1:8792/"); p.wait_for_timeout(3500); p.screenshot(path="desk-list.png")
        p.goto("http://127.0.0.1:8792/#t/581"); p.wait_for_timeout(3500); p.click("#tab-s"); p.wait_for_timeout(1000)
        p.screenshot(path="desk-581.png", full_page=False)
        print("errors:", errs)
finally:
    tun.terminate()
