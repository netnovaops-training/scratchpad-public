"""12-19 meteor-shower nights on the beta: night + clear, with and without ?meteors=shower; counts shooting stars over
40 s (stage._meteor appearances) and their sides. Signed in, real GPU."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1280, "height": 720}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" and "cloudflareinsights" not in m.text else None)
    sign_in(pg)
    for extra in ("", "&meteors=shower"):
        pg.goto("https://example.com/home/ivy-beta/app/beta.html?time=night&wx=clear" + extra, wait_until="networkidle")
        r = pg.evaluate("""async () => { const st = document.querySelector('.stage'); let n = 0, on = false, sides = [];
            for (let i = 0; i < 400; i++) { await new Promise(r => setTimeout(r, 100)); const m = st && st._meteor;
              if (m && !on) { n++; sides.push(Math.sign(m.dx)); } on = !!m; }
            return { shower: st && st._shower, n, sides }; }""")
        print(extra or "normal", r)
    print("errors", errs)
