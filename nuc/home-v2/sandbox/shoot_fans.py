"""shoot_fans.py (2026-11-24): Fans & temps screenshots without a listening server: Playwright answers every request from disk, with the
same strict CSP serve.py sends. Writes shots/fans-<w>x<h>-<scheme>.png and reports console/CSP errors, overflow,
and what the card shows (row count, status words, bar widths)."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent   # used instead of serve.py when this machine may not open a port
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
TYPES = {"html": "text/html; charset=utf-8", "css": "text/css", "js": "text/javascript", "woff2": "font/woff2",
         "json": "application/json"}
OUT = ROOT / "shots"
reduced = "--reduced" in sys.argv


def handle(route):
    path = route.request.url.split("://", 1)[1].split("/", 1)[1].split("?")[0]
    rest = path.split("/", 1)[1] if "/" in path else ""
    rest = rest or "index.html"
    f = ROOT / "sandbox/fixtures/jason.json" if rest == "me.json" else ROOT / rest
    if not f.exists() or ".." in rest:
        return route.fulfill(status=404, body="no")
    route.fulfill(status=200, body=f.read_bytes(), headers={"Content-Security-Policy": CSP, "Cache-Control": "no-store",
                                                            "Content-Type": TYPES[f.suffix[1:]]})


bad = 0
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for w, h in ((390, 844), (1440, 900)):
        for scheme in ("dark", "light"):
            ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme,
                                reduced_motion="reduce" if reduced else "no-preference")
            ctx.route("**/*", handle)
            pg = ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("http://home.test/jason/", wait_until="networkidle")
            pg.wait_for_timeout(1900)
            over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
            info = pg.evaluate("""() => { const c = document.querySelector('.card[data-kind=fans]'); if (!c) return null;
              const rows = [...c.querySelectorAll('.hw-r')];
              return {rows: rows.length, pill: c.querySelector('.pill')?.textContent, cols: getComputedStyle(c.querySelector('.hw')).columnCount,
                      width: Math.round(c.getBoundingClientRect().width),
                      sample: rows.slice(0, 4).concat(rows.slice(-6)).map(r => r.textContent.replace(/\\s+/g, ' ') + ' [' + (r.querySelector('.fill')?.style.getPropertyValue('--w') || '-') + ']'),
                      transition: getComputedStyle(c.querySelector('.hw-r .fill')).transitionDuration}; }""")
            name = f"fans-{w}x{h}-{scheme}{'-reduced' if reduced else ''}.png"
            if not reduced:
                pg.screenshot(path=str(OUT / name), full_page=True)
                pg.locator(".card[data-kind=fans]").screenshot(path=str(OUT / name.replace(".png", "-card.png")))
            ok = not errs and over <= 0 and info
            bad += not ok
            print(name, "ok" if ok else f"PROBLEM overflow={over} errors={errs[:3]}", info)
            ctx.close()
    b.close()
sys.exit(1 if bad else 0)
