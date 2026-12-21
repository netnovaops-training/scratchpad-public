"""12-18: relax with the clock at 23:20 (night scene has the train): stereo files load from sounds-st, the train
plays once (request seen), no page errors."""
from playwright.sync_api import sync_playwright
SHIFT = """(() => { const R = Date, t0 = new R(); t0.setHours(23, 19, 50); const off = t0 - R.now();
  class D extends R { constructor(...a) { a.length ? super(...a) : super(R.now() + off); } static now() { return R.now() + off; } }
  window.Date = D; })();"""
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"]); pg = b.new_page()
    reqs, errs = [], []
    pg.on("request", lambda r: reqs.append(r.url) if "/media/sounds" in r.url else None); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(SHIFT); pg.goto("https://relax.example.com/?t=3"); pg.wait_for_timeout(2500); pg.click("#start")
    pg.wait_for_timeout(40000)
    print("sound files:", sorted({u.split("/media/")[1] for u in reqs})); print("errors", errs[:5]); b.close()
