"""12-18 probe the 1-px dark line at the strip/photo cut: read .skyx last rows, .skyp/.skyr first rows at one column."""
import sys, calendar
from playwright.sync_api import sync_playwright
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--enable-gpu", "--use-angle=d3d11"]); pg = b.new_page(viewport={"width": 1600, "height": 900})
    if not sign_in(pg): sys.exit("sign-in failed")
    pg.goto("https://gallery.example.com/screen/living.html?scene=ivy-pond"); pg.wait_for_timeout(9000)
    pg.evaluate("window.gardenSet('time','day'); window.gardenSet('weather','sun')"); pg.wait_for_timeout(3000)
    print(pg.evaluate("""() => { const out = {}; const fx = 290 / 1536;
      for (const c of ['skyx', 'skyp', 'skyr']) { const e = document.querySelector('.stage .' + c); if (!e) { out[c] = 'none'; continue; }
        const r = e.getBoundingClientRect(), x = Math.round(e.width * fx), g = e.getContext('2d');
        const rows = c === 'skyx' ? [...Array(6)].map((_, i) => e.height - 6 + i) : [0, 1, 2, 3];
        out[c] = { css: [r.top.toFixed(2), r.bottom.toFixed(2), r.height.toFixed(2)], px: [e.width, e.height],
          v: rows.map(y => [y, ...g.getImageData(x, y, 1, 1).data]) }; }
      const p = document.querySelector('.stage .pic').getBoundingClientRect(); out.pic = [p.top.toFixed(2), p.height.toFixed(2)];
      return JSON.stringify(out); }"""))
