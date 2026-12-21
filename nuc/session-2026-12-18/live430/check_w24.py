"""12-19 4:30 w24 check (signed in): relax.example.com, /screen (redirects to relax), /home; new ?v= on the engine
scripts, damage + lens loaded, console/page errors, one picture each, phone + desktop."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OLD = ("cloudflareinsights", "ERR_NAME_NOT_RESOLVED")
with sync_playwright() as p:
    b = p.chromium.launch()
    for vw, vh in ((1440, 900), (412, 915)):
        pg = b.new_page(viewport={"width": vw, "height": vh}); errs = []
        pg.on("console", lambda m: m.type == "error" and not any(o in m.text for o in OLD) and errs.append(m.text)); pg.on("pageerror", lambda e: errs.append(str(e)))
        sign_in(pg)
        for url in ("https://relax.example.com/", "https://example.com/screen", "https://example.com/home"):
            errs.clear(); pg.goto(url, wait_until="networkidle"); pg.wait_for_timeout(7000)
            srcs = pg.evaluate("""[...document.querySelectorAll('script[src]'), ...[...document.querySelectorAll('iframe')].flatMap(f => { try { return [...f.contentDocument.querySelectorAll('script[src]')]; } catch (e) { return []; } })]
                .map(s => s.src).filter(s => /living-|screen/.test(s)).map(s => s.split('/').pop())""")
            vs = sorted({s.split("?v=")[-1] for s in srcs if "?v=" in s})
            print(vw, url, "->", pg.url[:45], "| versions", vs, "| damage/lens", sum("damage" in s or "lens" in s for s in srcs), "| errors", errs[:4])
            pg.screenshot(path=f"w24-{vw}-{url.split('/')[2].split('.')[0]}{url.split('/')[-1]}.jpg", quality=80)
        pg.close()
    b.close()
