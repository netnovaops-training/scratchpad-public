"""Cross-fade loop check: jump a streamed bed to 6 s before its end, record the mixer level every 20 ms for 9 s
(solo), and list the players for that clip before/after. Pass = level never 0, a fresh player takes over, old freed."""
import os
from playwright.sync_api import sync_playwright
D = os.path.dirname(os.path.abspath(__file__)); NEW = os.path.join(D, "screen.js")
INIT = "window._auds = []; const _A = window.Audio; window.Audio = function (...a) { const x = new _A(...a); _auds.push(x); return x; };"
BUSY = "_auds.filter(a => a.src && !a.src.startsWith('blob:')).map(a => [a.src.split('/').pop(), a.paused, +a.currentTime.toFixed(1)])"
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(INIT); pg.route("**/screen.js?*", lambda r: r.fulfill(path=NEW, content_type="text/javascript"))
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(4000); pg.click("#start"); pg.wait_for_timeout(20000)
    print("before", pg.evaluate(BUSY))
    res = pg.evaluate("""async () => { const {ctx, master} = ScreenApp.audio(); const an = ctx.createAnalyser(); an.fftSize = 512; master.connect(an);
      const a = _auds.find(x => x.src.includes('breeze_calm') && !x.paused); if (!a) return 'no breeze';
      const others = _auds.filter(x => !x.src.includes('breeze_calm') && !x.paused); others.forEach(x => x.muted = true);
      a.currentTime = a.duration - 6; await new Promise(r => a.addEventListener('seeked', r, {once: true}));
      const d = new Float32Array(512), lv = []; const t0 = performance.now();
      while (performance.now() - t0 < 9000) { an.getFloatTimeDomainData(d); lv.push(Math.sqrt(d.reduce((s, v) => s + v*v, 0) / 512)); await new Promise(r => setTimeout(r, 20)); }
      others.forEach(x => x.muted = false); const srt = [...lv].sort((x, y) => x - y);
      return {samples: lv.length, zeros: lv.filter(v => v < 1e-4).length, p5: +srt[lv.length/20|0].toFixed(4), median: +srt[lv.length>>1].toFixed(4)}; }""")
    print("cross-fade level:", res)
    pg.wait_for_timeout(2000); print("after", pg.evaluate(BUSY), "| players made", pg.evaluate("_auds.length"), "| errors", errs[:3])
    b.close()
