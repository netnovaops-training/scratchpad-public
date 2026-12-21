import subprocess, sys, time
from playwright.sync_api import sync_playwright
root = sys.argv[1]; tag = sys.argv[2] if len(sys.argv) > 2 else "local"
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8932", "--bind", "127.0.0.1", "-d", root], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for scheme in ("dark", "light"):
            for name, vp in (("phone", {"width": 390, "height": 844}), ("desktop", {"width": 1366, "height": 900})):
                ctx = b.new_context(viewport=vp, color_scheme=scheme, device_scale_factor=1)
                pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
                pg.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text[:150]))
                pg.goto("http://127.0.0.1:8932/index.html"); pg.wait_for_timeout(3000)
                pg.locator(".shelf").first.evaluate("e => e.scrollIntoView({block:'start', behavior:'instant'})"); pg.wait_for_timeout(2500)
                info = pg.evaluate("""() => ({n: document.querySelectorAll('.cp-card-link').length,
                   modes: [...new Set([...document.querySelectorAll('.cp-card-link')].map(l => l.dataset.cp3))],
                   active: document.querySelectorAll('.cp3-active').length, off: document.querySelectorAll('.cp3-off').length,
                   w: Math.round(document.querySelector('.cp-card').getBoundingClientRect().width), sw: document.documentElement.scrollWidth})""")
                pg.screenshot(path=f"C:/tmp/captainlive/{tag}-{scheme}-{name}.png")
                print(scheme, name, info, errs[:4]); ctx.close()
        b.close()
finally:
    srv.terminate()
