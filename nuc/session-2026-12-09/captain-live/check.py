import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
URL = sys.argv[1]
JS = """() => { const L = [...document.querySelectorAll('.cp-card-link')]; return {n: L.length,
  modes: [...new Set(L.map(l => l.dataset.cp3))], active: document.querySelectorAll('.cp3-active').length,
  booting: document.querySelectorAll('.cp3-boot').length, off: document.querySelectorAll('.cp3-off').length,
  light: matchMedia('(prefers-color-scheme: light)').matches}; }"""
with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme, rm in ((("dark", "no-preference"),) if "quick" in sys.argv else (("dark", "no-preference"), ("light", "no-preference"), ("dark", "reduce"))):
        ctx = b.new_context(viewport={"width": 412, "height": 823}, color_scheme=scheme, reduced_motion=rm)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text[:160]))
        if not sign_in(pg): print("sign-in failed"); sys.exit(1)
        pg.goto(URL); pg.wait_for_timeout(3000)
        pg.locator(".shelf").nth(1).evaluate("e => e.scrollIntoView({block:'start', behavior:'instant'})"); pg.wait_for_timeout(2000)
        before = pg.evaluate(JS)
        cdp = ctx.new_cdp_session(pg); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4}); cdp.send("Performance.enable")
        m = lambda: {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        m0 = m(); pg.wait_for_timeout(10000); m1 = m()
        idle = round((m1["TaskDuration"] - m0["TaskDuration"]) / 10 * 100)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
        if scheme == "dark" and rm == "no-preference" and "quick" not in sys.argv:
            pg.wait_for_timeout(55000)   # past the 60 s rebuild
            after = pg.evaluate(JS)
        else: after = None
        motion = pg.evaluate("() => [...document.querySelectorAll('.cp-card-glow')].slice(0,3).map(g => getComputedStyle(g, '::before').animationName)")
        print(scheme, rm, "before", before, "idle%", idle, "after65s", after, "glow anim", motion, "errors", errs[:5])
        ctx.close()
    b.close()
