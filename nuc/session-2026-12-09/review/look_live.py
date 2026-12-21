"""Open the real /tickets/preview/ through an ssh tunnel (owner header read from the NUC, never printed)."""
import subprocess, time
from playwright.sync_api import sync_playwright
email = subprocess.run(["ssh", "server@100.64.0.10", "grep -m1 '^ADMIN = ' ~/learning-src/todo_api.py | cut -d'\"' -f2"],
                       capture_output=True, text=True).stdout.strip()
tun = subprocess.Popen(["ssh", "-N", "-L", "8790:127.0.0.1:8788", "server@100.64.0.10"]); time.sleep(3)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); p = b.new_page(viewport={"width": 390, "height": 844}, extra_http_headers={"X-Auth-Email": email})
        p.route("**/tickets/**", lambda r: r.continue_(url=r.request.url.replace("/tickets/", "/", 1)))
        errs = []; p.on("pageerror", lambda e: errs.append(str(e)[:120])); p.on("response", lambda r: r.status >= 400 and errs.append(f"{r.status} {r.url[-50:]}"))
        p.goto("http://127.0.0.1:8790/"); p.wait_for_timeout(3000)
        print("title:", p.title()); print("facts:", p.inner_text("#facts").replace("\n", " | ")); print("count:", p.inner_text("#count"))
        p.screenshot(path="live-list.png")
        p.click("[data-waitq]"); p.wait_for_timeout(800); print("after link:", p.inner_text("#count"))
        p.click("#filterb"); p.wait_for_timeout(500); print("filter:", p.inner_text("#filter")[:300].replace(chr(10), " | ")); p.keyboard.press("Escape"); p.goto("http://127.0.0.1:8790/#t/1165"); p.wait_for_timeout(3000); print("ticket:", p.inner_text(".no"))
        print("errors:", errs or "none"); b.close()
finally:
    tun.terminate()
