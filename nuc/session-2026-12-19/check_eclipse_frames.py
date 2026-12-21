"""12-19 beta: NASA eclipse pictures play in the sky. ?eclipse=lunar loops 90 s (30 in, 30 total, 30 out);
crops the sky-strip canvas (.skyx) around the moon at 5 stages, and around the sun at solar totality.
Also confirms each picture loaded once and only when an eclipse ran. Signed in, real GPU."""
import base64, sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/moon/"
CROP = """(kind) => { const s = window.gardenSky, p = kind === 'lunar' ? s.moonPos : s.sunPos, b = document.querySelector('.skyx');
  if (!p || !b) return null; const c = document.createElement('canvas'), R = Math.round(b.height * (kind === 'lunar' ? .35 : .6));
  c.width = c.height = 2 * R; c.getContext('2d').drawImage(b, p.x * b.width - R, p.y * b.height - R, 2 * R, 2 * R, 0, 0, 2 * R, 2 * R);
  return { k: +(s[kind] || 0).toFixed(3), url: c.toDataURL('image/png'),
    res: performance.getEntriesByType('resource').filter(e => /eclipse-/.test(e.name)).map(e => e.name.split('/').pop()) }; }"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" and "cloudflareinsights" not in m.text else None)
    sign_in(pg)
    base = "https://example.com/home/ivy-beta/app/beta.html?"
    pg.goto(base + "time=night&wx=clear", wait_until="networkidle"); pg.wait_for_timeout(6000)
    print("plain night, eclipse files fetched:", pg.evaluate(CROP, "lunar")["res"] if pg.evaluate(CROP, "lunar") else "no moon")
    for kind, q, stops in (("lunar", "time=night&wx=clear&eclipse=lunar", (8, 20, 45, 70, 82)),
                           ("solar", "time=day&wx=clear&eclipse=solar", (45,))):
        pg.goto(base + q, wait_until="networkidle")   # the loop clock is the page's performance.now()
        for st in stops:
            pg.wait_for_timeout(max(0, st * 1000 - pg.evaluate("performance.now()")))
            r = pg.evaluate(CROP, kind)
            if not r: print(kind, st, "no body in sky"); continue
            open(OUT + f"ecl-{kind}-{st}.png", "wb").write(base64.b64decode(r["url"].split(",")[1]))
            print(kind, st, "k", r["k"], "files", r["res"])
    print("errors", errs)
