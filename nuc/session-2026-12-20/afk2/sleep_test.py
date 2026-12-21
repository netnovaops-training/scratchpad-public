"""12-20 afk2: sleep timer + lock-screen metadata on relax, branch files served via route, fake clock.
Usage: sleep_test.py   (serves screen-sleep-test.js: "30 min" = 1 minute, real time ~2 min)"""
import re
from playwright.sync_api import sync_playwright
B = "D:/scratchpad/nuc/session-2026-12-20/afk2/branch/"
FILES = {"/": "index.html", "/index.html": "index.html", "/screen.js": "screen.js", "/screen-sleep.js": "screen-sleep-test.js", "/screen.css": "screen.css"}
TYPES = {"html": "text/html", "js": "application/javascript", "css": "text/css"}
def serve(route):
    path = re.sub(r"^https://relax\.example\.com", "", route.request.url).split("?")[0]
    f = FILES[path]; r = route.fetch()
    route.fulfill(status=200, body=open(B + f, encoding="utf-8").read(), headers={**{k: v for k, v in r.headers.items() if k.lower() in ("content-security-policy",)}, "content-type": TYPES[f.split(".")[-1]]})
ST = """() => ({ info: document.getElementById('sleepInfo').textContent, chips: [...document.querySelectorAll('#sleep button')].map(b => b.textContent + (b.getAttribute('aria-pressed') === 'true' ? '*' : '')),
  vol: +document.getElementById('radio').volume.toFixed(2), paused: document.getElementById('radio').paused, src: !!document.getElementById('radio').src,
  ctx: window.ScreenApp.audio().ctx && window.ScreenApp.audio().ctx.state, gain: window.ScreenApp.audio().master && +window.ScreenApp.audio().master.gain.value.toFixed(2),
  meta: navigator.mediaSession.metadata && navigator.mediaSession.metadata.title, ps: navigator.mediaSession.playbackState })"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"]); ctx = b.new_context(viewport={"width": 1280, "height": 800}); pg = ctx.new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.route(lambda u: re.sub(r"\?.*", "", u).replace("https://relax.example.com", "") in FILES and "relax.example.com" in u, serve)
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(4000)
    pg.click("#start"); pg.wait_for_timeout(8000)
    pg.click("#menuBtn"); pg.click("summary:has-text('Sound and music')")
    print("before pick", pg.evaluate(ST))
    pg.click("#sleep button:has-text('30 min')"); pg.wait_for_timeout(2000)
    print("picked 30", pg.evaluate(ST))
    pg.wait_for_timeout(28000); print("start-fade", pg.evaluate(ST)); pg.wait_for_timeout(30000); print("mid-fade", pg.evaluate(ST))
    pg.wait_for_timeout(35000); print("after", pg.evaluate(ST))
    pg.click("#sleep button:has-text('Off')"); pg.wait_for_timeout(3000); print("off again", pg.evaluate(ST))
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-20/afk2/sleep-panel.png")
    print("errors", errs)
