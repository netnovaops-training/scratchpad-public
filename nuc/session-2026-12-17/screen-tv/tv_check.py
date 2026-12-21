"""12-18 check for the /screen "Outside" TV (new/): menu sections, modern + old TV, dials, wallpaper picker,
resolution, the lake playing in the TV frame. Playwright routes serve new/ (no server); media/index.json is the real
index (test-index.json), art pictures are a generated stand-in, videos and radio are blocked. Open-Meteo is live.
Run: py -3.14 tv_check.py   -> prints results, screenshots in shots/tv-*.png
"""
import json, pathlib
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent
NEW, SHOTS = HERE / "new", HERE / "shots"
SHOTS.mkdir(exist_ok=True)
IDX = (HERE / "test-index.json").read_text(encoding="utf-8")
TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
         ".webp": "image/webp", ".png": "image/png", ".mp4": "video/mp4"}
SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200"><defs><linearGradient id="g"><stop offset="0" '
       'stop-color="#3a6b8a"/><stop offset="1" stop-color="#c98b5a"/></linearGradient></defs><rect width="320" height="200" fill="url(#g)"/></svg>')


def route(r):
    u = r.request.url
    if "open-meteo" in u:
        return r.continue_()
    if "x.test" not in u:
        return r.abort()
    p = u.split("://x.test/screen/", 1)[-1].split("?")[0] or "index.html"
    if p == "media/index.json":
        return r.fulfill(body=IDX, content_type="application/json")
    if p.startswith("media/art/"):
        return r.fulfill(body=SVG, content_type="image/svg+xml")
    if p.startswith("media/"):
        return r.fulfill(status=404, body="")
    f = NEW / p
    if f.is_file():
        return r.fulfill(body=f.read_bytes(), content_type=TYPES.get(f.suffix, "application/octet-stream"))
    r.fulfill(status=404, body="")


def state(pg):
    return pg.evaluate("""() => { const st = document.querySelector('#stage').getBoundingClientRect(), f = document.querySelector('#outside');
      const fd = f.contentDocument, cv = fd && fd.querySelector('canvas');
      return { stage: [Math.round(st.x), Math.round(st.y), Math.round(st.width), Math.round(st.height)],
               frame: f.hidden ? 'hidden' : f.getAttribute('src'), sceneOn: !!(fd && fd.documentElement.classList.contains('scene-on')),
               canvas: cv ? [cv.width, cv.height] : null, tv: document.body.dataset.tv,
               open: [...document.querySelectorAll('#panel details')].filter(d => d.open).map(d => d.querySelector('summary').textContent) }; }""")


with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, vp in [("desktop", {"width": 1440, "height": 900}), ("phone", {"width": 390, "height": 844})]:
        pg = b.new_page(viewport=vp)
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/*", route)
        pg.goto("http://x.test/screen/")
        pg.click("#start")
        pg.wait_for_timeout(5000)
        print(name, "full:", state(pg))
        pg.screenshot(path=str(SHOTS / f"tv-{name}-full.png"))
        pg.click("#menuBtn"); pg.wait_for_timeout(1500)
        print(name, "menu modern:", state(pg))
        pg.screenshot(path=str(SHOTS / f"tv-{name}-modern.png"))
        pg.click("#panel summary:has-text('TV and picture')")
        pg.click("#tvStyle button:has-text('Old-fashioned')"); pg.wait_for_timeout(800)
        k = pg.locator("#knobs .knob").last.bounding_box()
        pg.mouse.move(k["x"] + k["width"] / 2, k["y"] + 20); pg.mouse.down(); pg.mouse.move(k["x"] + k["width"] / 2, k["y"] - 30, steps=5); pg.mouse.up()
        print(name, "old + music dial up:", state(pg), "mVol", pg.eval_on_selector("#mVol", "e => e.value"),
              "osd", pg.eval_on_selector("#osd", "o => o.classList.contains('show')"))
        pg.screenshot(path=str(SHOTS / f"tv-{name}-old.png"))
        pg.click("#res button:has-text('Low')"); pg.wait_for_timeout(3000)
        print(name, "res low:", state(pg))
        pg.click("#panel summary:has-text('Wallpaper')")
        pg.click("#wallMode button:has-text('Still')"); pg.wait_for_timeout(1200)
        pg.click("#artGrid .tile >> nth=4"); pg.wait_for_timeout(1500)
        print(name, "still pic 5:", state(pg), "art tiles", pg.locator("#artGrid .tile").count())
        pg.screenshot(path=str(SHOTS / f"tv-{name}-still.png"))
        print(name, "saved:", pg.evaluate("JSON.parse(localStorage.getItem('screen.v1'))"))
        pg.reload(); pg.wait_for_timeout(1500)
        print(name, "after reload: tv", pg.evaluate("document.body.dataset.tv"), "wall/art",
              pg.evaluate("[JSON.parse(localStorage.getItem('screen.v1')).wall, JSON.parse(localStorage.getItem('screen.v1')).art]"))
        print(name, "page errors:", errs)
        pg.close()
    b.close()
