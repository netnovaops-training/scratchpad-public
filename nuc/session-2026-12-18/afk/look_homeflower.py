# 12-18 preview: /home with the patched garden.js/garden.css/flower-light.json served from D:\ (live files untouched).
# Run: pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- python look_homeflower.py [orig]
import os, sys, io
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
D = "D:/scratchpad/nuc/session-2026-12-18/afk/home-flower/"
orig = len(sys.argv) > 1 and sys.argv[1] == "orig"
def route(rt):
    u = rt.request.url.split("?")[0]
    for name, ct in (("garden.js", "text/javascript"), ("garden.css", "text/css"), ("flower-light.json", "application/json")):
        if u.endswith("/" + name) and not orig:
            return rt.fulfill(body=open(D + name, "rb").read(), content_type=ct)
    rt.continue_()
with sync_playwright() as p:
    b = p.chromium.launch()
    for vp, tag in (({"width": 1280, "height": 1600}, "tall"),):
        ctx = b.new_context(viewport=vp, device_scale_factor=1); pg = ctx.new_page()
        errs = []; pg.on("console", lambda m: m.type == "error" and errs.append(m.text)); pg.on("pageerror", lambda e: errs.append(str(e)))
        sign_in(pg); pg.route("**/home/**", route)
        pg.goto("https://example.com/home/", wait_until="networkidle"); pg.wait_for_timeout(5000)
        info = pg.evaluate("""()=>({cls:document.documentElement.className, fl:getComputedStyle(document.documentElement).getPropertyValue('--gflower'),
            foot:getComputedStyle(document.querySelector('footer p')).color})""")
        print(tag, info, "errors:", errs[:3])
        for y in (0, 900, 2000):
            pg.evaluate(f"scrollTo(0,{y})"); pg.wait_for_timeout(700)
            pg.screenshot(path=f"{D}shot-{'orig' if orig else 'new'}-{tag}-{y}.png")
        ctx.close()
    b.close()
