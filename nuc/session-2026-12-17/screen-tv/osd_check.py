"""12-18 check for the /screen old-TV volume display (screen-osd.js) on the local copy in new/.

Serves new/ through Playwright routes (no server), fakes media/index.json, blocks the weather API.
Checks: + key -> MUS band with the right number and lit bars; ] key -> SFX; buttons in the menu; the band is
hidden again 3 s after the last press; no page errors. Screenshots to shots/.
Run: py -3.14 osd_check.py
"""
import json, pathlib, time
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent
NEW, SHOTS = HERE / "new", HERE / "shots"
SHOTS.mkdir(exist_ok=True)
IDX = {"videos": [], "art": [], "sounds": [], "stations": {}}
TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}


def route(r):
    u = r.request.url
    if "open-meteo" in u:
        return r.abort()
    p = u.split("://x.test/screen/", 1)[-1].split("?")[0] or "index.html"
    if p == "media/index.json":
        return r.fulfill(body=json.dumps(IDX), content_type="application/json")
    f = NEW / p
    if f.is_file():
        return r.fulfill(body=f.read_bytes(), content_type=TYPES.get(f.suffix, "application/octet-stream"))
    r.fulfill(status=404, body="")


with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 720})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/*", route)
    pg.goto("http://x.test/screen/")
    pg.wait_for_selector("#start")
    pg.click("#start")
    osd = pg.locator("#osd")
    st = lambda: pg.evaluate("""() => { const o = document.querySelector('#osd');
        return { on: o.classList.contains('show'), op: getComputedStyle(o).opacity, label: o.querySelector('.osd-label').textContent,
                 num: o.querySelector('.osd-num').textContent, lit: o.querySelectorAll('i.on').length }; }""")
    print("start:", st())
    for _ in range(3):
        pg.keyboard.press("+")
    print("after + x3:", st())
    pg.screenshot(path=str(SHOTS / "osd-mus.png"))
    pg.keyboard.press("[")
    print("after [:", st())
    pg.screenshot(path=str(SHOTS / "osd-sfx.png"))
    time.sleep(3.6)
    print("3.6 s later:", st())
    pg.click("#menuBtn")
    pg.click("[data-vol='mus:-5']")
    print("MUS - button:", st(), "slider", pg.eval_on_selector("#mVol", "e => e.value"))
    for _ in range(12):
        pg.keyboard.press("Escape") if False else None
    pg.click("#close")
    for _ in range(20):
        pg.keyboard.press("-")
    print("music to 0:", st())
    pg.screenshot(path=str(SHOTS / "osd-zero.png"))
    print("saved:", pg.evaluate("localStorage.getItem('screen.v1')"))
    pg.set_viewport_size({"width": 390, "height": 844})
    for _ in range(20):
        pg.keyboard.press("]")
    pg.screenshot(path=str(SHOTS / "osd-phone.png"))
    print("phone sfx max:", st())
    pg.set_viewport_size({"width": 390, "height": 844})
    both = lambda: pg.evaluate("""() => [...document.querySelectorAll('#osd .osd-row')].filter(r => !r.hidden)
        .map(r => r.dataset.kind + ' ' + r.querySelector('.osd-num').textContent + ' lit ' + r.querySelectorAll('i.on').length)""")
    pg.mouse.click(200, 300)
    pg.click("#remote [data-vol='all:-5']")
    print("VOL - both:", both())
    pg.click("#remote [data-mute='sfx']")
    print("mute SFX:", both())
    pg.click("#remote [data-vol='all:5']"); pg.click("#remote [data-vol='all:5']")
    print("VOL + x2 with SFX muted:", both())
    pg.screenshot(path=str(SHOTS / "osd-both-phone.png"))
    pg.keyboard.press("AudioVolumeDown")
    print("remote key VOL down:", both())
    print("saved:", pg.evaluate("localStorage.getItem('screen.v1')"))
    print("page errors:", errs)
    b.close()
