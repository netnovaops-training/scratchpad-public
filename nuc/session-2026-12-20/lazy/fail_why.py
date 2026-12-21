"""Why do streamed sound requests show as failed? Print failure text and whether the players are playing."""
from playwright.sync_api import sync_playwright
import os
T = "D:/scratchpad/nuc/session-2026-12-20/afk2/tree"
INIT = "window._auds = []; const _A = window.Audio; window.Audio = function (...a) { const x = new _A(...a); _auds.push(x); return x; };"
def serve(route):
    from urllib.parse import urlparse
    p = urlparse(route.request.url).path.lstrip("/") or "index.html"; f = os.path.join(T, p)
    route.fulfill(path=f) if os.path.isfile(f) else route.continue_()
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(); pg.add_init_script(INIT)
    pg.on("requestfailed", lambda r: print("FAILED", r.url.split('/')[-1], r.failure))
    pg.route("https://relax.example.com/**", serve)
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(3000); pg.click("#start"); pg.wait_for_timeout(15000)
    print(pg.evaluate("_auds.filter(a => a.src && !a.src.startsWith('blob:')).map(a => [a.src.split('/').pop(), a.paused, +a.currentTime.toFixed(1), a.error && a.error.code])"))
    b.close()
