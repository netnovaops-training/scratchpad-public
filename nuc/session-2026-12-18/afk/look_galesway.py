# 12-18 check the gale sway change: optical flow between frames 150 ms apart in a hurricane, old shader vs new.
# Reports the 95th-percentile displacement (px) and how far apart flow vectors stay alike (coherence length, px).
import sys, io, numpy as np, cv2
from playwright.sync_api import sync_playwright
U = "http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time=day&wx=hurricane"
OLD = open("D:/scratchpad/nuc/session-2026-12-18/afk/shader-old.js", "rb").read()
def grab(pg):
    return cv2.cvtColor(cv2.imdecode(np.frombuffer(pg.screenshot(), np.uint8), 1), cv2.COLOR_BGR2GRAY)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=angle"])
    for tag in ("old", "new"):
        pg = b.new_page(viewport={"width": 1280, "height": 720})
        if tag == "old": pg.route("**/living-shader.js*", lambda r: r.fulfill(body=OLD, content_type="text/javascript"))
        pg.add_init_script("window.addEventListener('load',()=>{const s=document.createElement('style');s.textContent='canvas.fx,canvas.lens{visibility:hidden}';document.head.append(s)})")
        pg.goto(U); pg.wait_for_timeout(9000)
        mags, coh = [], []
        for i in range(4):
            a = grab(pg); pg.wait_for_timeout(150); c = grab(pg)
            fl = cv2.calcOpticalFlowFarneback(a[300:700, 140:1140], c[300:700, 140:1140], None, .5, 3, 15, 3, 5, 1.2, 0)
            m = np.hypot(fl[..., 0], fl[..., 1]); mags.append(np.percentile(m, 95))
            fx = fl[..., 0] - fl[..., 0].mean(); ac = [np.corrcoef(fx[:, :-d].ravel(), fx[:, d:].ravel())[0, 1] for d in (4, 16, 48, 120)]
            coh.append(ac)
        print(tag, "p95 move px:", round(float(np.mean(mags)), 2), " x-flow alike at 4/16/48/120 px:", [round(float(v), 2) for v in np.mean(coh, 0)])
        pg.close()
    b.close()
