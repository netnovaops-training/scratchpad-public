# 12-18 check living-lens.js: rain beads on the lens (count, running), sun bloom/flare at evening, reduced motion = no lens canvas.
from playwright.sync_api import sync_playwright
U = "http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer"
O = "D:/scratchpad/nuc/session-2026-12-18/afk/"
with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, q, wait in (("rain", "&time=day&wx=rain", 25000), ("storm", "&time=day&wx=hurricane", 20000), ("evening", "&time=evening&wx=clear", 6000)):
        pg = b.new_page(viewport={"width": 1280, "height": 720}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(U + q); pg.wait_for_timeout(wait)
        r = pg.evaluate("""()=>{const L=Living.ctx, k=L.sky||{}; return {lens:!!document.querySelector('canvas.lens'), beads:L.lens?L.lens.beads.length:-1,
          running:L.lens?L.lens.beads.filter(b=>b.vy>0).length:-1, rain:+(k.rain||0).toFixed(2), sun:k.sunPos?{a:+k.sunPos.a.toFixed(2),low:+k.sunPos.low.toFixed(2)}:null}}""")
        print(tag, r, "errors:", errs[:2]); pg.screenshot(path=O + f"lens-{tag}.png"); pg.close()
    ctx = b.new_context(viewport={"width": 1280, "height": 720}, reduced_motion="reduce"); pg = ctx.new_page()
    pg.goto(U + "&time=day&wx=rain"); pg.wait_for_timeout(5000)
    print("reduced motion lens canvas:", pg.evaluate("!!document.querySelector('canvas.lens')"))
    b.close()
