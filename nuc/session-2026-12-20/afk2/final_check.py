"""Serve the whole afk/2026-12-20 branch tree in place of relax and load it on phone + desktop.
Counts page errors, failed requests and checks the new pieces exist (sleep chips, manifest, og)."""
import mimetypes, os, sys
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), "tree")
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("image/webp", ".webp")
def serve(route):
    p = urlparse(route.request.url).path.lstrip("/") or "index.html"
    f = os.path.join(ROOT, p)
    if os.path.isfile(f):
        route.fulfill(status=200, path=f, content_type=mimetypes.guess_type(f)[0] or "application/octet-stream")
    else:
        route.continue_()
bad = 0
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, ctx_args in [("desktop", dict(viewport={"width":1440,"height":900})),
                           ("pixel7", pw.devices["Pixel 7"]), ("iphoneSE", pw.devices["iPhone SE"])]:
        c = b.new_context(**ctx_args); pg = c.new_page()
        errs, fails = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("requestfailed", lambda r: fails.append(r.url))
        pg.route("https://relax.example.com/**", serve)
        pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(4000)
        info = pg.evaluate("""() => ({sleep: document.querySelectorAll('#sleep button').length,
            manifest: !!document.querySelector('link[rel=manifest]'),
            og: document.querySelector('meta[property="og:image"]')?.content,
            start: !!document.querySelector('#start')})""")
        pg.click("#start"); pg.wait_for_timeout(5000)
        pg.screenshot(path=os.path.join(os.path.dirname(__file__), f"final_{name}.png"))
        fails = [u for u in fails if "cloudflareinsights" not in u]
        print(name, info, "errors", errs[:3], "failed", fails[:5])
        bad += len(errs) + len(fails)
        c.close()
    b.close()
print("BAD", bad); sys.exit(1 if bad else 0)
