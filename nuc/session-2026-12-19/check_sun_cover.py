"""12-19 sun behind the strip trees (beta): sky.sunCover sampled over 6 s for day and evening; shows it moves with the
leaves (min/max), the sun position, 0 errors, a crop around the sun. Signed in, real GPU."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: m.type == "error" and "cloudflareinsights" not in m.text and errs.append(m.text[:200]))
    sign_in(pg)
    for tm in ("day", "evening", "morning"):
        pg.goto(f"https://example.com/home/ivy-beta/app/beta.html?add=hang&time={tm}&wx=clear", wait_until="networkidle")
        pg.wait_for_timeout(5000)
        v = pg.evaluate("""async () => { const o = []; for (let i = 0; i < 30; i++) { await new Promise(r => setTimeout(r, 200));
            const s = window.gardenSky; o.push([s.sunCover ?? -1, s.sunAt && s.sunAt.map(x => +x.toFixed(3))]); } return o; }""")
        cs = [x[0] for x in v]
        print(tm, "v", pg.evaluate("[...document.scripts].map(s=>s.src).find(s=>/living-sky/.test(s)).split('v=')[1]"),
              "sunAt", v[-1][1], "cover min/max/mean %.2f %.2f %.2f" % (min(cs), max(cs), sum(cs) / len(cs)))
        pg.screenshot(path=OUT + f"suncover-{tm}.png")
    print("errors", errs)
