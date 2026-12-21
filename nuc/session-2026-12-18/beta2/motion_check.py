"""12-19 tree-map motion check (signed in): two frames 0.4 s apart per weather, diff heat map saved next to the frame.
Pieces moving independently show as separate bright patches; seams tearing show as thin bright lines along piece edges."""
import sys, io
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops, ImageOps
OUT = "D:/scratchpad/nuc/session-2026-12-18/beta2/"
U = "https://example.com/home/ivy-beta/app/beta.html?time=day&wx="
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900})
    errs = []; pg.on("console", lambda m: m.type == "error" and "cloudflareinsights" not in m.text and errs.append(m.text)); pg.on("pageerror", lambda e: errs.append(str(e)))
    sign_in(pg)
    for wx in sys.argv[1:] or ["clear", "wind"]:
        pg.goto(U + wx + "&add=", wait_until="networkidle"); pg.wait_for_timeout(6000)
        a = Image.open(io.BytesIO(pg.screenshot())).convert("RGB"); pg.wait_for_timeout(400)
        c = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
        d = ImageOps.autocontrast(ImageChops.difference(a, c).convert("L"), cutoff=1)
        a.save(OUT + f"motion-{wx}-a.jpg", quality=85); d.save(OUT + f"motion-{wx}-diff.png")
        print(wx, "mean diff", round(sum(ImageChops.difference(a, c).convert("L").getdata()) / (a.width * a.height), 2))
    print("treemap flag:", pg.evaluate("fetch('/home/ivy-beta/app/living/manifest.json').then(r=>r.json()).then(j=>j.scenes.find(s=>s.id=='ivy-pond').treemap)"))
    print("errors:", errs[:6]); b.close()
