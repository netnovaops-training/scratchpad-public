"""h8_measure.py [LOCAL_DIR] - /home picture requests on a cold first load, signed in, phone 390 + desktop 1366.
With LOCAL_DIR, home.js/home.css are served from that folder (test a change before it goes live; route() turns the
HTTP cache off, so both runs are cold). Prints image requests and bytes by folder after load + 3 s, then after
scrolling to the bottom, and how many app tiles show their picture (.glyph.art) out of all tiles."""
import os, sys, mimetypes
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
URL = "https://example.com/home/"
LOCAL = sys.argv[1] if len(sys.argv) > 1 else None


def router(route):
    u = route.request.url.split("?")[0]
    if LOCAL and "/home/" in u and u.endswith((".js", ".css")):
        f = os.path.join(LOCAL, u.split("/home/", 1)[1])
        if os.path.isfile(f):
            return route.fulfill(path=f, content_type=mimetypes.guess_type(f)[0])
    route.continue_()


def tally(rows):
    out = {}
    for u, n in rows:
        k = "icons" if "/icons/" in u else "junk" if "/junk/" in u else "other"
        c, b = out.get(k, (0, 0)); out[k] = (c + 1, b + n)
    tot = sum(c for c, _ in out.values()), sum(b for _, b in out.values())
    return " ".join(f"{k} {c}/{b // 1024}KB" for k, (c, b) in sorted(out.items())) + f" | all {tot[0]}/{tot[1] // 1024}KB"


with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    for w in (390, 1366):
        c = b.new_context(viewport={"width": w, "height": 860}, storage_state=st); c.route("**/*", router)
        p = c.new_page(); rows = []
        p.on("requestfinished", lambda r: r.resource_type == "image" and rows.append((r.url, r.sizes()["responseBodySize"])))
        p.goto(URL, wait_until="load"); p.wait_for_timeout(3000)
        tiles = "[document.querySelectorAll('.app .glyph.art').length, document.querySelectorAll('.app').length]"
        print(f"{w}px load: {tally(rows)}  tiles with art {p.evaluate(tiles)}")
        for _ in range(40):
            p.mouse.wheel(0, 500); p.wait_for_timeout(120)
        p.wait_for_timeout(1500)
        print(f"{w}px scrolled: {tally(rows)}  tiles with art {p.evaluate(tiles)}")
        c.close()
    b.close()
