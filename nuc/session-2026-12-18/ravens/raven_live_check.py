"""12-19: ravens (beta change 8, the only one Jason approved) moved onto the live /home engine. Signs in (ticket_shot's
sign_in, creds from pass-cli run), opens /home, lists console errors, calls flocks until a raven group is up, saves
two pictures. Run like ticket_shot.py (venv python, pass-cli run --env-file crawl.refs)."""
import sys, time
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-18/ravens/"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900})
    errs = []; pg.on("console", lambda m: m.type == "error" and errs.append(m.text)); pg.on("pageerror", lambda e: errs.append(str(e)))
    sign_in(pg); pg.goto("https://example.com/home/", wait_until="networkidle"); pg.wait_for_timeout(6000)
    v = pg.evaluate("() => [...document.scripts].map(s => s.src).filter(s => /living-sky/.test(s))")
    n = pg.evaluate("""() => { const L = window.Living && Living.ctx; if (!L || !L.sky || !L.sky.life) return 'no sky.life';
        for (let i = 0; i < 40 && !L.sky.life.flocks.some(f => f.raven); i++) L.sky.life.flock();
        return L.sky.life.flocks.filter(f => f.raven).map(f => f.birds.length); }""")
    print("sky:", v, "raven groups:", n)
    for i in (1, 2): pg.wait_for_timeout(3000); pg.screenshot(path=OUT + f"live-{i}.jpg", quality=85)
    print("errors:", errs[:8]); b.close()
