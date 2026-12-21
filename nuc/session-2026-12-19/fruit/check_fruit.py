"""12-19 beta hang add-on: ripeness + storm drops. Day, ?add=hang&fruit forced via ?ripe=0 / 1 (green vs over-ripe
shots), then ?fall=1 (forced storm): count drops over 30 s, items left hidden, rings, caption; reduced-motion run
(fade only). Signed in, real GPU."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-19/fruit/"
B = "https://example.com/home/ivy-beta/app/beta.html?add=hang&time=day&wx=clear&xmas=0&fruit=1"
ST = """() => { const b = document.querySelector('.addon-hang'); if (!b) return null;
  const it = [...b.querySelectorAll('.hang-branch > .hang-item')];
  return { items: it.length, canvases: it.filter(e => e.tagName === 'CANVAS').length, fruit: it.filter(e => e._kind === 'fruit').length,
    hidden: it.filter(e => e.style.visibility === 'hidden' || e.style.opacity === '0').length,
    falling: b.querySelectorAll('.hang-drop').length, note: (document.querySelector('.lnote') || {}).textContent || '' }; }"""
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    for tag, rm in (("motion", "no-preference"), ("reduce", "reduce")):
        ctx = br.new_context(viewport={"width": 1600, "height": 900}, reduced_motion=rm); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        sign_in(pg)
        if tag == "motion":
            for r in ("0", "1", "0.95"):
                pg.goto(B + "&ripe=" + r, wait_until="networkidle"); pg.wait_for_timeout(6000)
                print("ripe", r, pg.evaluate(ST)); pg.screenshot(path=OUT + f"ripe-{r}.png")
        pg.goto(B + "&fall=1&ripe=0.95", wait_until="networkidle"); pg.wait_for_timeout(5000); print(tag, "start", pg.evaluate(ST))
        for i in range(6):
            pg.wait_for_timeout(5000); r = pg.evaluate(ST); print(tag, (i + 1) * 5, "s", r)
            if tag == "motion" and r and r["falling"] and i < 3: pg.screenshot(path=OUT + f"fall-{i}.png")
        print(tag, "errors", errs); ctx.close()
