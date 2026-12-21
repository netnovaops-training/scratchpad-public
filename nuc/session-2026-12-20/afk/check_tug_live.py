"""12-20 water wind + tug live check: relax (forced hurricane) and /home load w42, branches lean, 0 errors, water crop."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1600, "height": 900}); msgs, got = [], []
    pg.on("console", lambda m: msgs.append(m.text[:200]) if m.type in ("warning", "error") and "cloudflareinsights" not in m.text else None)
    pg.on("pageerror", lambda e: msgs.append(str(e)[:200]))
    pg.on("response", lambda r: got.append((r.status, r.url.split("/")[-1])) if "w42" in r.url else None)
    sign_in(pg)
    for t, url in (("relax", "https://relax.example.com/living.html?time=day&wx=hurricane"), ("home", "https://example.com/home")):
        got.clear(); pg.goto(url, wait_until="load"); pg.wait_for_timeout(9000)
        pg.evaluate("() => { const s = window.gardenSky; if (s) Object.assign(s, {wind: 1, tw: 1, gale: 1, tg: 1}); }")
        pg.wait_for_timeout(3000)
        print(t, "w42 loaded", sorted(set(got)))
        print(t, "transforms", pg.evaluate("() => [...document.querySelectorAll('.hang-branch, .hang-branch > .hang-item')].slice(0,4).map(e => e.style.transform)"))
        pg.screenshot(path=f"{OUT}tug-live-{t}.png")
    print("console", msgs)
