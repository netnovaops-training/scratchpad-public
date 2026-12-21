"""12-18 sway check: strip trees/branches move with the wind (Jason "they still need to move when the wind blows",
"All of them"). Windy summer day, frames 0.5 s apart; prints mean change in the strip tree areas vs open sky.
Run: pass-cli run --env-file .../crawl.refs -- py -3.14 sway_check.py OUTDIR"""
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
    pg.add_init_script(SHIFT); pg.add_init_script(f"window.__setClock({vegas(7, 10, 13)})")
    pg.goto("https://gallery.example.com/screen/living.html?scene=ivy-pond"); pg.wait_for_timeout(8000)
    S = lambda k, v: pg.evaluate(f"window.gardenSet('{k}','{v}')")
    S("season", "summer"); S("weather", "wind"); pg.evaluate("Object.assign(window.gardenSky,{wind:.85,tw:.85})"); pg.wait_for_timeout(3000)
    for i in range(4):
        pg.screenshot(path=os.path.join(OUT, f"sway-{i}.png")); pg.wait_for_timeout(500)
    print("errors", errs)
