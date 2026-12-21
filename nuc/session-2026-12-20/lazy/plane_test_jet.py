"""Plane sounds: force a jet (&plane=1) and a contrail plane (gardenSky.life.plane()), log every 5 s where each plane
is and which plane clips play. Expect: high rumble ~25 s after the contrail plane appears; jet pass at about
dur/2 - 9 s; both end after the plane is gone + delay. Branch screen.js + new sounds routed in."""
import json, os, time
from playwright.sync_api import sync_playwright
D = os.path.dirname(os.path.abspath(__file__)); exec(open(os.path.join(D, "sound_plan_test.py")).read().split("with sync_playwright()")[0])
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    c = b.new_context(viewport={"width": 1440, "height": 900}); pg = c.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:150])); pg.add_init_script(INIT)
    pg.add_init_script("localStorage.setItem('screen.v1', JSON.stringify({mode: 'pinned', season: 'summer', time: 'day', wx: 'clear'}))")
    pg.route("https://relax.example.com/**", route)
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(2500)
    pg.evaluate("(() => { const f = document.getElementById('outside'); if (!f.src.includes('plane=1')) f.src += '&plane=1'; })()")
    pg.wait_for_timeout(5000); pg.click("#start")
    t0 = time.time(); forced = False
    while time.time() - t0 < 130:
        st = pg.evaluate("""(() => { const s = document.getElementById('outside').contentWindow.gardenSky, l = s && s.life; if (!l) return null;
          return { high: l.planes.map(p => +p.x.toFixed(2)), jet: l.jets.map(j => +(j.x0 + (j.x1 - j.x0) * Math.min(1, j.t / j.dur)).toFixed(2) + '@' + Math.round(j.t) + '/' + Math.round(j.dur)) }; })()""")
        if False: pg.evaluate("document.getElementById('outside').contentWindow.gardenSky.life.plane()"); forced = True
        clips = [x for x in pg.evaluate(BUSY) if x.startswith("plane")]
        print(f"{int(time.time() - t0):4}s sky {st} | plane clips {clips} t={pg.evaluate("_auds.filter(a=>a.src.includes('plane_overhead')&&!a.paused).map(a=>+a.currentTime.toFixed(0))")}")
        pg.wait_for_timeout(10000)
    print("errors", errs[:3]); b.close()
