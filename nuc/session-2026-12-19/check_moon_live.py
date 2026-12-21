"""12-19 live: moon-v2, halo, eclipses on relax + /home. Per page: ?eclipse=solar (day) and ?eclipse=lunar (night),
45 s in = totality; prints sky.solar/lunar, which eclipse/moon pictures loaded, the lunar strip cells drawn, errors.
Signed in, real GPU."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
HOOK = """(() => { const d = CanvasRenderingContext2D.prototype.drawImage; window.__ecl = new Set();
  CanvasRenderingContext2D.prototype.drawImage = function (im, ...a) {
    if (im && im.src && /eclipse-lunar-strip/.test(im.src) && a.length === 8) { const C = im.width / 8; window.__ecl.add((a[1] / C) * 8 + a[0] / C); }
    return d.call(this, im, ...a); }; })()"""
ST = """() => { const s = window.gardenSky || {}; return { solar: s.solar, lunar: s.lunar, moon: !!s.moonPos,
  files: [...new Set(performance.getEntriesByType('resource').map(e => e.name.split('?')[0].split('/').pop()).filter(n => /eclipse-|moon-v2|living-sky/.test(n)))],
  cells: [...(window.__ecl || [])].sort((a, b) => a - b) }; }"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" and "cloudflareinsights" not in m.text and "ERR_NAME_NOT_RESOLVED" not in m.text else None)
    sign_in(pg); pg.add_init_script(HOOK)
    for name, u in (("relax", "https://relax.example.com/living.html?"), ("home", "https://example.com/home/?")):
        for q in ("time=day&wx=clear&eclipse=solar", "time=night&wx=clear&eclipse=lunar"):
            pg.goto(u + q, wait_until="networkidle"); pg.wait_for_timeout(45000)
            print(name, q.split("=")[-1], pg.evaluate(ST))
            pg.screenshot(path=f"D:/scratchpad/nuc/session-2026-12-19/moon/live-{name}-{q.split('=')[-1]}.png")
    print("errors", errs)
