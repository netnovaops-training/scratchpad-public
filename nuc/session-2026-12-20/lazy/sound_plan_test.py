"""Sound plan test on live relax with branch screen.js + 11 new sounds + sound list routed in. Pinned weather per
time of day; hive forced (&hive=1). Lists which clips play (players), the hive hum pan vs hive position, 0 errors."""
import json, os
from playwright.sync_api import sync_playwright
D = os.path.dirname(os.path.abspath(__file__)); NS = os.path.join(D, "new-sounds")
NEW = {f[:-5] for f in os.listdir(NS) if f.endswith(".opus")}
idx = json.load(open(os.path.join(D, "index.json"))); idx["sounds"] = sorted(set(idx["sounds"]) | NEW)
INIT = "window._auds = []; const _A = window.Audio; window.Audio = function (...a) { const x = new _A(...a); _auds.push(x); return x; };"
BUSY = "_auds.filter(a => a.src && !a.src.startsWith('blob:') && !a.paused).map(a => a.src.split('/').pop().split('.')[0]).sort()"
def route(r):
    u = r.request.url
    if "/screen.js?" in u: return r.fulfill(path=os.path.join(D, "screen.js"), content_type="text/javascript")
    if u.endswith("/media/index.json"): return r.fulfill(body=json.dumps(idx), content_type="application/json")
    n = u.split("/sounds-st/")[-1].split(".opus")[0] if "/sounds-st/" in u else None
    if n in NEW:   # Range support for the media element
        data = open(os.path.join(NS, n + ".opus"), "rb").read(); rg = r.request.headers.get("range")
        if rg:
            a, b = rg.split("=")[1].split("-"); a = int(a); b = int(b) if b else len(data) - 1
            return r.fulfill(status=206, body=data[a:b + 1], headers={"Content-Type": "audio/ogg", "Accept-Ranges": "bytes", "Content-Range": f"bytes {a}-{b}/{len(data)}"})
        return r.fulfill(body=data, headers={"Content-Type": "audio/ogg", "Accept-Ranges": "bytes"})
    r.continue_()
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    for t in ("morning", "day", "evening", "night"):
        c = b.new_context(viewport={"width": 1440, "height": 900}); pg = c.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:150])); pg.add_init_script(INIT)
        pg.add_init_script("localStorage.setItem('screen.v1', JSON.stringify({mode: 'pinned', season: 'summer', time: '%s', wx: 'clear'}))" % t)
        pg.route("https://relax.example.com/**", route)
        pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(2500)
        pg.evaluate("(() => { const f = document.getElementById('outside'); if (f && !f.src.includes('hive=1')) f.src += '&hive=1'; })()")
        pg.wait_for_timeout(6000); pg.click("#start"); pg.wait_for_timeout(15000)
        first = pg.evaluate(BUSY)
        pg.wait_for_timeout(45000)   # a layer tick or two (hive hum, maybe a fly-by)
        hive = pg.evaluate("""(() => { const d = document.getElementById('outside').contentDocument; const h = [...d.querySelectorAll('img')].find(i => /\\/hive-/.test(i.src) && i.getBoundingClientRect().width);
          if (!h) return null; const r = h.getBoundingClientRect(); return +(((r.left + r.width / 2) / d.documentElement.clientWidth) * 2 - 1).toFixed(2); })()""")
        print(f"{t:8} start: {first}\n         +45s: {pg.evaluate(BUSY)} | hive at pan {hive} | errors {errs[:2]}")
        c.close()
    b.close()
