"""12-20 afk2: branch relax with reduced motion + keyboard only: Tab order from load, focus visible, Enter on Start,
Settings by keyboard, sleep chips reachable, Escape closes; errors. Usage: a11y_test.py"""
import re
from playwright.sync_api import sync_playwright
B = "D:/scratchpad/nuc/session-2026-12-20/afk2/branch/"
FILES = {"/": ("index.html", "text/html"), "/screen.js": ("screen.js", "application/javascript"), "/screen-sleep.js": ("screen-sleep.js", "application/javascript"),
         "/screen.css": ("screen.css", "text/css"), "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json")}
def serve(route):
    path = re.sub(r"^https://relax\.example\.com", "", route.request.url).split("?")[0]; f, t = FILES[path]; r = route.fetch()
    route.fulfill(status=200, body=open(B + f, "rb").read(), headers={"content-type": t, **({"content-security-policy": r.headers.get("content-security-policy", "")} if path == "/" else {})})
FOC = "() => { const e = document.activeElement; return (e.getAttribute('aria-label') || e.textContent || e.tagName).trim().replace(/\\s+/g, ' ').slice(0, 30) + (getComputedStyle(e).outlineStyle !== 'none' ? ' [ring]' : ' [NO RING]'); }"
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce"); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
    pg.route(lambda u: "relax.example.com" in u and re.sub(r"^https://relax\.example\.com", "", u).split("?")[0] in FILES, serve)
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(4000)
    print("load focus", pg.evaluate(FOC))
    pg.keyboard.press("Enter"); pg.wait_for_timeout(2500); print("after Enter", pg.evaluate(FOC))
    seq = []
    for _ in range(12): pg.keyboard.press("Tab"); seq.append(pg.evaluate(FOC))
    print("tab", seq)
    pg.keyboard.press("Escape"); pg.focus("#menuBtn"); pg.keyboard.press("Enter"); pg.wait_for_timeout(800)
    print("panel open", pg.evaluate("() => !document.getElementById('panel').hidden"), pg.evaluate(FOC))
    pg.evaluate("() => document.querySelectorAll('#panel details').forEach(d => d.open = d.querySelector('#sleep') ? true : d.open)")
    pg.focus("#sleep button:nth-child(3)"); pg.keyboard.press("Enter"); pg.wait_for_timeout(500)
    print("sleep via keyboard", pg.evaluate("() => [document.getElementById('sleepInfo').textContent, [...document.querySelectorAll('#sleep button')].map(b => b.getAttribute('aria-pressed'))]"), pg.evaluate(FOC))
    pg.keyboard.press("Escape"); pg.wait_for_timeout(400); print("escape closes", pg.evaluate("() => document.getElementById('panel').hidden"), pg.evaluate(FOC))
    print("scene frame animating under reduced motion?", pg.evaluate("() => { const f = document.getElementById('outside'); return f && f.contentWindow && f.contentWindow.matchMedia('(prefers-reduced-motion: reduce)').matches; }"))
    print("errors", errs)
