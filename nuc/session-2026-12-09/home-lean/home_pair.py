"""home_pair.py URL LEAN BEFORE - back-to-back viewport shots, motion on, live-files vs lean-files, 3 s after load,
phone + desktop; writes a side-by-side PNG per width into C:/tmp/tix/home-pair/."""
import sys, os, mimetypes
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
from PIL import Image
URL, LEAN, BEFORE = sys.argv[1:4]; OUT = "C:/tmp/tix/home-pair"; os.makedirs(OUT, exist_ok=True)
def router(d):
    def h(route):
        u = route.request.url.split("?")[0]
        if "/home/" in u and u.endswith((".js", ".css")):
            f = os.path.join(d, u.split("/home/", 1)[1])
            if os.path.isfile(f): return route.fulfill(path=f, content_type=mimetypes.guess_type(f)[0])
        route.continue_()
    return h
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    for w in (390, 1366):
        ims = []
        for d in (BEFORE, LEAN):
            c = b.new_context(viewport={"width": w, "height": 860}, storage_state=st, device_scale_factor=2); c.route("**/*", router(d))
            p = c.new_page(); p.goto(URL, wait_until="load"); p.wait_for_timeout(3000)
            f = f"{OUT}/{'lean' if d == LEAN else 'live'}-{w}.png"; p.screenshot(path=f); ims.append(Image.open(f)); c.close()
        W, H = ims[0].size; s = Image.new("RGB", (W * 2 + 40, H), "white"); s.paste(ims[0], (0, 0)); s.paste(ims[1], (W + 40, 0))
        s.save(f"{OUT}/side-by-side-{w}.png")
    b.close()
print("ok")
