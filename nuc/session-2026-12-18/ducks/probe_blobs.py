"""12-18 find the pale shapes at the back of the pond (Jason: "put in by the ducks"). Relax page, 9 AM summer,
wait for the ducks, then screenshot with layers turned off one by one. Run: py -3.14 -u probe_blobs.py"""
import calendar
from playwright.sync_api import sync_playwright
SHIFT = """(() => { const R = Date; window.__off = 0; const now = () => R.now() + window.__off;
  class D extends R { constructor(...a) { a.length ? super(...a) : super(now()); } static now() { return now(); } }
  window.Date = D; window.__setClock = (ms) => { window.__off = ms - R.now(); }; })();"""
t = calendar.timegm((2027, 7, 10, 9 + 7, 0, 0)) * 1000
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--enable-gpu", "--use-angle=d3d11"]); pg = b.new_page(viewport={"width": 1600, "height": 900})
    pg.add_init_script(SHIFT); pg.add_init_script(f"window.__setClock({t})")
    pg.goto("https://relax.example.com/living.html?scene=ivy-pond&v=w16"); pg.wait_for_timeout(6000)
    S = lambda k, v: pg.evaluate(f"window.gardenSet('{k}','{v}')")
    S("season", "summer"); S("weather", "calm"); S("time", "day"); pg.wait_for_timeout(25000)
    clip = {"x": 0, "y": 330, "width": 1600, "height": 260}
    pg.screenshot(path="b0-all.png", clip=clip)
    print(pg.evaluate("""[...document.querySelectorAll('.stage > *, .stage canvas, .stage video, .stage img')].slice(0,40).map(e =>
      e.tagName + '.' + e.className + ' ' + (e.id||'') + ' op=' + getComputedStyle(e).opacity + ' ' + (e.src||'').split('/').pop())"""))
    pg.evaluate("document.querySelectorAll('.actor, .face').forEach(e => e.style.visibility='hidden')"); pg.wait_for_timeout(500)
    pg.screenshot(path="b1-noducks.png", clip=clip)
    pg.evaluate("document.querySelectorAll('video').forEach(e => e.style.visibility='hidden')"); pg.wait_for_timeout(500)
    pg.screenshot(path="b2-novideo.png", clip=clip)
    pg.evaluate("document.querySelectorAll('canvas').forEach(e => e.style.visibility='hidden')"); pg.wait_for_timeout(500)
    pg.screenshot(path="b3-nocanvas.png", clip=clip)
    b.close()
