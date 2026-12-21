"""Design review shots of /tickets/preview/ (phone + desktop, dark + light). Owner header read from the NUC, never printed."""
import subprocess, time
from playwright.sync_api import sync_playwright
email = subprocess.run(["ssh", "server@100.64.0.10", "grep -m1 '^ADMIN = ' ~/learning-src/todo_api.py | cut -d'\"' -f2"],
                       capture_output=True, text=True).stdout.strip()
tun = subprocess.Popen(["ssh", "-N", "-L", "8790:127.0.0.1:8788", "server@100.64.0.10"]); time.sleep(3)
U = "http://127.0.0.1:8790/preview/"
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for name, vp, scheme in (("phone-dark", (390, 844), "dark"), ("desk-light", (1280, 900), "light")):
            p = b.new_page(viewport={"width": vp[0], "height": vp[1]}, color_scheme=scheme, extra_http_headers={"X-Auth-Email": email})
            p.route("**/tickets/**", lambda r: r.continue_(url=r.request.url.replace("/tickets/", "/", 1)))
            errs = []; p.on("pageerror", lambda e: errs.append(str(e)[:120]))
            p.goto(U); p.wait_for_timeout(2500); p.screenshot(path=f"{name}-list.png")
            for t in (1165, 1092):
                p.goto(f"{U}#t/{t}"); p.wait_for_timeout(2500)
                p.screenshot(path=f"{name}-{t}-top.png")
                for sel, tag in (("#sum", "sum"), (".radar, svg.radar", "radar"), ("svg.gline, .speed svg", "speed")):
                    el = p.locator(sel).first
                    if el.count():
                        el.scroll_into_view_if_needed(); p.wait_for_timeout(300); el.screenshot(path=f"{name}-{t}-{tag}.png")
            p.keyboard.press("Tab"); p.keyboard.press("Tab")
            print(name, "focus:", p.evaluate("document.activeElement.outerHTML.slice(0,80)"), "errors:", errs or "none")
            p.close()
        b.close()
finally:
    tun.terminate()
