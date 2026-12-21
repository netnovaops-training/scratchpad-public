"""Streamed sounds: watch the <audio> players directly (init script records every Audio made). Checks: which
players are busy, quiet() pauses and resumes them, sounds-off frees them, and the level across a loop wrap."""
import os
from playwright.sync_api import sync_playwright
D = os.path.dirname(os.path.abspath(__file__)); NEW = os.path.join(D, "screen.js")
INIT = "window._auds = []; const _A = window.Audio; window.Audio = function (...a) { const x = new _A(...a); _auds.push(x); return x; };"
BUSY = "_auds.filter(a => a.src && !a.src.startsWith('blob:')).map(a => [a.src.split('/').pop(), a.loop, a.paused, +a.currentTime.toFixed(1), +(a.duration||0).toFixed(0)])"
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script(INIT); pg.route("**/screen.js?*", lambda r: r.fulfill(path=NEW, content_type="text/javascript"))
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(4000); pg.click("#start"); pg.wait_for_timeout(20000)
    print("players made", pg.evaluate("_auds.length"), "busy", pg.evaluate(BUSY))
    pg.evaluate("ScreenApp.quiet(true)"); pg.wait_for_timeout(1500); print("quiet ->", pg.evaluate(BUSY))
    pg.evaluate("ScreenApp.quiet(false)"); pg.wait_for_timeout(2500); print("resume ->", pg.evaluate(BUSY))
    # loop wrap: level every 20 ms from 1.5 s before the end to 1.5 s after, on the first looping player, solo
    res = pg.evaluate("""async () => { const {ctx, master} = ScreenApp.audio(); const an = ctx.createAnalyser(); an.fftSize = 512; master.connect(an);
      const a = _auds.find(x => x.loop && x.src && !x.src.startsWith('blob:') && !x.paused); if (!a) return 'no looping player';
      const others = _auds.filter(x => x !== a && !x.paused); others.forEach(x => x.muted = true);
      a.currentTime = a.duration - 1.5; await new Promise(r => a.addEventListener('seeked', r, {once: true}));
      const d = new Float32Array(512), lv = [], ts = [];
      const t0 = performance.now(); while (performance.now() - t0 < 3000) { an.getFloatTimeDomainData(d); lv.push(Math.sqrt(d.reduce((s, v) => s + v*v, 0) / 512)); ts.push(+a.currentTime.toFixed(2)); await new Promise(r => setTimeout(r, 20)); }
      others.forEach(x => x.muted = false);
      const wrap = ts.findIndex((t, i) => i && t < ts[i-1]); const med = [...lv].sort((x,y)=>x-y)[lv.length>>1];
      return {lv: lv.map((v,i)=>[ts[i], +v.toFixed(3)]).slice(Math.max(0,wrap-15), wrap+15), file: a.src.split('/').pop(), wrapAt: wrap, median: +med.toFixed(4), minNearWrap: +Math.min(...lv.slice(Math.max(0, wrap-8), wrap+8)).toFixed(4), minOverall: +Math.min(...lv).toFixed(4)}; }""")
    print("loop wrap:", res)
    b.close(); raise SystemExit
    pg.click("#menuBtn"); pg.wait_for_timeout(800); pg.evaluate("document.getElementById('amb').click()"); pg.wait_for_timeout(9000)
    print("sounds off ->", pg.evaluate(BUSY), "| errors", errs[:3])
    b.close()
