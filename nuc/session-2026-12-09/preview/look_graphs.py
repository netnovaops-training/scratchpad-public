"""Real-data check of the Page speed + Security sections on the live-data preview (owner header never printed)."""
import subprocess, time, sys
from playwright.sync_api import sync_playwright
email = subprocess.run(["ssh", "server@100.64.0.10", "grep -m1 '^ADMIN = ' ~/learning-src/todo_api.py | cut -d'\"' -f2"],
                       capture_output=True, text=True).stdout.strip()
tun = subprocess.Popen(["ssh", "-N", "-L", "8790:127.0.0.1:8788", "server@100.64.0.10"]); time.sleep(3)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); p = b.new_page(viewport={"width": 390, "height": 844}, extra_http_headers={"X-Auth-Email": email})
        p.route("**/tickets/**", lambda r: r.continue_(url=r.request.url.replace("/tickets/", "/", 1)))
        errs = []; p.on("pageerror", lambda e: errs.append(str(e)[:120]))
        for t in sys.argv[1:]:
            p.goto(f"http://127.0.0.1:8790/preview/#t/{t}"); p.wait_for_timeout(3500)
            for sel, name in ((".gline", "speed"), (".radars", "security")):
                el = p.query_selector(sel)
                print(t, name, "drawn" if el else "not shown")
                if el:
                    p.evaluate("e => { let s = e.closest('section'); s && s.querySelectorAll('[hidden]').forEach(h => h.hidden = false); s && s.classList.add('open'); }", el)
                    p.evaluate("e => e.scrollIntoView()", el); p.wait_for_timeout(300)
                    try: el.screenshot(path=f"real-{t}-{name}.png")
                    except Exception as x: print("  shot failed", str(x)[:60])
        print("errors:", errs or "none"); b.close()
finally:
    tun.terminate()
