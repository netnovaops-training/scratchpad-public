"""12-20 lazy live check: /home (signed in) and relax load living-clouds w48, only the needed cloud pictures load,
0 page errors; relax on 3 devices with Start, sounds streamed (only ERR_ABORTED range cancels allowed)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-20/lazy/"
CL = "performance.getEntriesByType('resource').filter(e=>e.name.includes('/clouds/')).map(e=>e.name.split('/clouds/')[1].split('?')[0]).sort()"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); msgs, got = [], []
    pg.on("pageerror", lambda e: msgs.append(str(e)[:200]))
    pg.on("response", lambda r: got.append((r.status, r.url.split("/")[-1])) if "w48" in r.url else None)
    sign_in(pg)
    pg.goto("https://example.com/home", wait_until="load"); pg.wait_for_timeout(15000)
    fr = next((f for f in pg.frames if "garden" in f.url or f == pg.main_frame), pg.main_frame)
    print("home w48", sorted(set(got)), "| clouds", [f.evaluate(CL) for f in pg.frames if f.evaluate(CL)], "| errors", msgs)
    pg.screenshot(path=OUT + "home-live.png"); b.close()
    b = p.chromium.launch()
    for name, a in [("desktop", dict(viewport={"width": 1440, "height": 900})), ("pixel7", p.devices["Pixel 7"]), ("iphoneSE", p.devices["iPhone SE"])]:
        c = b.new_context(**a); pg = c.new_page(); errs, fails = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("requestfailed", lambda r: fails.append((r.url.split("/")[-1], r.failure)) if not (".opus" in r.url and "ABORTED" in (r.failure or "")) and "cloudflareinsights" not in r.url else None)
        pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(3000); pg.click("#start"); pg.wait_for_timeout(15000)
        fr = [f for f in pg.frames if "living.html" in f.url][0]
        print(name, "clouds", fr.evaluate(CL), "| errors", errs[:2], "| failed", fails[:3])
        if name == "desktop":
            pg.click("#menuBtn"); pg.wait_for_timeout(1500); pg.screenshot(path=OUT + "relax-live-panel.png")
        c.close()
    b.close()
