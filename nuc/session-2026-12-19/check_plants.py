"""12-19 plants add-on on the ivy beta: sprites load from the global library (/ai-art/scene-library/), placed count,
0 errors, screenshot (desktop) + crop of the path edge."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); errs, lib = [], []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: m.type == "error" and "cloudflareinsights" not in m.text and errs.append(m.text[:200]))
    pg.on("response", lambda r: "/ai-art/scene-library/" in r.url and lib.append(r.status))
    sign_in(pg)
    pg.goto("https://example.com/home/ivy-beta/app/beta.html?add=hang,plants&time=day&wx=clear", wait_until="networkidle")
    pg.wait_for_timeout(10000)
    print("library requests:", len(lib), "statuses:", sorted(set(lib)))
    print("sprite canvas:", pg.evaluate("!!document.querySelector('canvas.lyr')"), pg.evaluate("[...document.scripts].map(s=>s.src.split('/').slice(-2).join('/')).filter(s=>/plants|hang/.test(s))"), pg.evaluate("!!(window.Living && Living.ctx && Living.ctx.scene.layers)"))
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-19/plants-beta.png")
    print("errors", errs)
