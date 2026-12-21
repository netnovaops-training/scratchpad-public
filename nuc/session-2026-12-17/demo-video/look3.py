"""12-18 look at the live lake with the sky strip: summer day 13:00, clear night 23:30 (+ shooting star), storm.
Clock faked with a Date shift (the sky follows it). Run: pass-cli run --env-file .../crawl.refs -- python look2.py OUTDIR"""
import sys, os, calendar
from playwright.sync_api import sync_playwright
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
OUT = sys.argv[1]
SHIFT = """(() => { const R = Date; window.__off = 0; const now = () => R.now() + window.__off;
  class D extends R { constructor(...a) { a.length ? super(...a) : super(now()); } static now() { return now(); } }
  window.Date = D; window.__setClock = (ms) => { window.__off = ms - R.now(); }; })();"""
vegas = lambda mo, d, h, mi=0: calendar.timegm((2027, mo, d, h + 7, mi, 0)) * 1000
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--enable-gpu", "--use-angle=d3d11"]); pg = b.new_page(viewport={"width": 1600, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
    if not sign_in(pg): sys.exit("sign-in failed")
    pg.add_init_script(SHIFT)
    pg.add_init_script(f"window.__setClock({vegas(7, 10, 13)})")
    pg.goto("https://gallery.example.com/screen/living.html?scene=ivy-pond&v=w16"); pg.wait_for_timeout(8000)
    S = lambda k, v: pg.evaluate(f"window.gardenSet('{k}','{v}')")
    S("season", "summer"); S("weather", "calm"); pg.wait_for_timeout(20000)
    pg.screenshot(path=os.path.join(OUT, "look3-day.png"))
    pg.evaluate(f"window.__setClock({vegas(7, 10, 23, 30)})"); S("weather", "sun"); S("time", "night"); pg.wait_for_timeout(14000)
    pg.evaluate("window.gardenMeteor()"); pg.wait_for_timeout(300)
    pg.screenshot(path=os.path.join(OUT, "look3-night.png"))
    S("weather", "rain"); S("time", "day"); pg.evaluate(f"window.__setClock({vegas(7, 10, 16)})"); pg.wait_for_timeout(4000)
    for i in range(120):
        if pg.evaluate("(window.Living.ctx.flash || 0) > .5"): break
        pg.wait_for_timeout(200)
    pg.screenshot(path=os.path.join(OUT, "look3-storm.png"))
    print("errors", errs[:5])
    b.close()
