"""12-17 check garden-sound.js: after the Sound tap, beds fade to levels that follow time / scene, a spot plays with
an answer, a flyover pans, no errors. Served from pond/ so ../audio/ resolves (as /ai-art/audio/ on the NUC)."""
from playwright.sync_api import sync_playwright
J = """() => { const s = window.gardenSound; if (!s) return 'no engine';
  return Object.entries(s.beds).map(([k, n]) => k + '=' + n.g.gain.value.toFixed(2) + (n.el.paused ? ' (paused)' : (n.el.currentTime == null ? ' synth' : ' t' + n.el.currentTime.toFixed(0)))).join(', '); }"""
with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"]); pg = br.new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto("http://127.0.0.1:8732/web/index.html"); pg.wait_for_timeout(2000)
    pg.click("button[data-k=time][data-v=day]"); pg.click("button[data-k=season][data-v=summer]"); pg.click("#sound")
    pg.wait_for_timeout(9000); print("day summer pond:", pg.evaluate(J))
    pg.evaluate("gardenSound.spot('blue-jay')"); pg.wait_for_timeout(300)
    print("jay voices:", pg.evaluate("Object.entries(gardenSound.pool).map(([k,v])=>k+':'+v.map(n=>n.el.currentTime.toFixed(1)+'@'+n.el.playbackRate.toFixed(2)).join('|')).join(' ')"))
    pg.click("button[data-k=time][data-v=night]"); pg.wait_for_timeout(9000); print("night:", pg.evaluate(J))
    pg.click("button[data-k=weather][data-v=rain]"); pg.wait_for_timeout(9000); print("rain:", pg.evaluate(J))
    print("errors:", errs[:5]); br.close()
