"""home_check.py - Playwright check of the Living /home on the loopback test server: console errors, CSP violations,
buttons left, the scene mounted (scene id, time, season), WebGL on, screenshots at desktop + phone.
Usage: python -I home_check.py BASEURL OUTDIR [scene]"""
import sys, json, pathlib
from playwright.sync_api import sync_playwright
base, out = sys.argv[1], pathlib.Path(sys.argv[2]); out.mkdir(exist_ok=True)
q = f"?scene={sys.argv[3]}" if len(sys.argv) > 3 else ""
res = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp in [("desktop", {"width": 1440, "height": 900}), ("phone", {"width": 390, "height": 844})]:
        pg = b.new_page(viewport=vp, device_scale_factor=1)
        errs = []
        pg.on("console", lambda m: m.type in ("error", "warning") and errs.append(m.text[:200]))
        pg.on("response", lambda r: r.status >= 400 and errs.append(f"{r.status} {r.url}"))
        pg.on("pageerror", lambda e: errs.append("pageerror " + str(e)[:200]))
        pg.goto(base + "/home/" + q); pg.wait_for_timeout(9000)
        info = pg.evaluate("""() => ({
          scene: window.living && living.scene.id, root: {...document.getElementById('scene').dataset},
          on: document.documentElement.classList.contains('scene-on'),
          buttons: [...document.querySelectorAll('button')].map(b => b.textContent.trim()),
          gone: ['pause','motion-btn','prefs','scene-view','themes','lens','city'].filter(i => document.getElementById(i)),
          glb: !!document.querySelector('.glb') && document.querySelector('.glb').width,
          stage: (() => { const r = document.querySelector('.stage').getBoundingClientRect(); return [r.width|0, r.height|0]; })() })""")
        info["errors"] = errs
        res[name] = info
        pg.screenshot(path=str(out / f"home-{name}.png"))
        pg.screenshot(path=str(out / f"home-{name}-full.png"), full_page=True)
        pg.close()
    b.close()
print(json.dumps(res, indent=1))
