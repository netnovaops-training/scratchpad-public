"""tnew_test.py - New ticket page with self-hosted fonts + CSP, served to this test browser only: CSP violations,
page errors, fonts in use, mode switching, and side-by-side vs live."""
import sys, os
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
from PIL import Image, ImageChops
CSP = ("default-src 'none'; script-src 'sha256-k1UyVEFjqDatp1Ao6co01wmdMrLTn0nkMJte950aIys='; style-src 'self' 'unsafe-inline'; "
       "font-src 'self'; img-src 'self' data:; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
URL = "https://example.com/tickets/new/"
def ctx(b, st, lean, w):
    c = b.new_context(viewport={"width": w, "height": 900}, storage_state=st)
    def h(route):
        u = route.request.url
        if lean and u.split("?")[0] == URL and route.request.resource_type == "document":
            return route.fulfill(path="C:/tmp/tnew/index.html", content_type="text/html; charset=utf-8", headers={"Content-Security-Policy": CSP})
        if lean and "/tickets/new/fonts/" in u:
            return route.fulfill(path="C:/tmp/tnew/fonts/" + u.rsplit("/", 1)[1], content_type="font/woff2")
        route.continue_()
    c.route("**/*", h); return c
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    for w in (390, 1366):
        shots = []
        for lean in (False, True):
            c = ctx(b, st, lean, w); p = c.new_page(); bad = []
            p.on("console", lambda m: bad.append(m.text[:140]) if m.type in ("error", "warning") else None)
            p.on("pageerror", lambda e: bad.append("PAGEERROR " + str(e)[:140]))
            hosts = set(); p.on("request", lambda r: hosts.add(r.url.split("/")[2]))
            p.goto(URL, wait_until="load"); p.wait_for_timeout(2500)
            fonts = p.evaluate("[...document.fonts].filter(f=>f.status==='loaded').map(f=>f.family+' '+f.weight).sort().join(', ')")
            f = f"C:/tmp/tix/tnew-{'lean' if lean else 'live'}-{w}.png"; p.screenshot(path=f, full_page=True); shots.append(Image.open(f).convert("RGB"))
            radios = p.locator("input[type=radio]").count()
            print(w, "lean" if lean else "live", "| hosts", sorted(hosts), "| fonts", fonts, "| radios", radios, "| console", bad[:4])
            c.close()
        if shots[0].size == shots[1].size:
            d = ImageChops.difference(*shots).convert("L").point(lambda v: 255 if v > 24 else 0)
            print(w, f"{100*d.histogram()[255]/(shots[0].size[0]*shots[0].size[1]):.2f}% px differ", d.getbbox())
        else: print(w, "sizes", shots[0].size, shots[1].size)
    b.close()
