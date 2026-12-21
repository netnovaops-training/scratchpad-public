"""comet_check.py - rocks out of the cards (0 SVGs inside cards), 3 comets + 5 rocks animating over the apps; freezes
every belt animation mid-flight for one screenshot so a comet is surely in frame."""
import subprocess, sys, time
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8938", "--bind", "127.0.0.1", "-d", "C:/tmp/homebeta/beta"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1366, "height": 900}, color_scheme="dark"); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:8938/index.html"); pg.wait_for_timeout(1500)
        pg.locator("#apps-sec").scroll_into_view_if_needed(); pg.wait_for_timeout(1000)
        print("svg inside cards:", pg.locator(".card .deco svg, .app .deco svg").count(), "art tiles:", pg.locator(".app[data-art]").count())
        print("comets animating:", pg.evaluate("[...document.querySelectorAll('.belt .comet')].filter(c => c.getAnimations().length).length"),
              "rocks animating:", pg.evaluate("[...document.querySelectorAll('.belt .drift')].filter(c => c.getAnimations().length).length"))
        pg.evaluate("""document.querySelectorAll('.belt .comet').forEach((c, i) => c.getAnimations().forEach(a => {
            a.pause(); a.currentTime = a.effect.getTiming().duration * (0.05 + i * 0.03); }))""")
        pg.screenshot(path=sys.argv[1]); print("errors:", errs or "none")
        b.close()
finally:
    srv.terminate()
