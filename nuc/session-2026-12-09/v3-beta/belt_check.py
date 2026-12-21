"""belt_check.py - local check of belt_art_wx_patch.py on C:/tmp/homebeta/beta. /wx is mocked: first "home", then a
different city, to see one weather card at home and two away. Belt: animating when on screen, hidden under reduced
motion and with Motion off. Art: tiles with data-art. Shots to argv[1]."""
import json, subprocess, sys, time
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8935", "--bind", "127.0.0.1", "-d", "C:/tmp/homebeta/beta"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
WX = {"temp": 41, "feels": 36, "word": "Light rain", "icon": "rain", "hi": 44, "lo": 33, "rain": 70, "wind": 9,
      "wind_unit": "mph", "sunset": "4:31 PM", "hours": [], "place": "Burlington, VT", "home": False}
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for mode in ("away", "home"):
            pg = b.new_page(viewport={"width": 1366, "height": 900}, color_scheme="dark"); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            body = dict(WX) if mode == "away" else {**WX, "home": True, "place": None}
            pg.route("**/wx", lambda r, req=None, body=body: r.fulfill(status=200, content_type="application/json", body=json.dumps(body)))
            pg.goto("http://127.0.0.1:8935/index.html"); pg.wait_for_timeout(2000)
            wheres = pg.eval_on_selector_all("#bento .where", "x => x.map(e => e.textContent)")
            print(mode, "weather cards:", wheres, "errors", errs or "none")
            if mode == "away":
                pg.screenshot(path=f"{OUT}/wx-away.png")
                pg.locator("#apps-sec").scroll_into_view_if_needed(); pg.wait_for_timeout(1500)
                print("  art tiles:", pg.locator(".app[data-art]").count(), "of", pg.locator(".app").count())
                print("  belt rocks:", pg.locator(".belt .drift").count(), "animating:",
                      pg.evaluate("[...document.querySelectorAll('.belt .drift')].filter(d => d.getAnimations().length).length"),
                      "visible:", pg.evaluate("[...document.querySelectorAll('.belt .drift')].filter(d => getComputedStyle(d).visibility === 'visible').length"))
                pg.screenshot(path=f"{OUT}/belt-1.png"); pg.wait_for_timeout(4000); pg.screenshot(path=f"{OUT}/belt-2.png")
                pg.click("#motion-btn"); pg.wait_for_timeout(300)
                print("  motion off -> belt display:", pg.evaluate("getComputedStyle(document.querySelector('.belt')).display"))
            pg.close()
        ctx = b.new_context(reduced_motion="reduce", viewport={"width": 390, "height": 844}); pg = ctx.new_page()
        pg.goto("http://127.0.0.1:8935/index.html"); pg.wait_for_timeout(1500)
        pg.locator("#apps-sec").scroll_into_view_if_needed(); pg.wait_for_timeout(800)
        print("reduced motion -> visible rocks:", pg.evaluate("[...document.querySelectorAll('.belt .drift')].filter(d => getComputedStyle(d).visibility === 'visible').length"))
        pg.screenshot(path=f"{OUT}/phone-apps.png")
        b.close()
finally:
    srv.terminate()
