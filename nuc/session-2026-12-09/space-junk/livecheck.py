import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
JS = """() => ({v: [...document.scripts].map(s => s.src).find(s => s.includes('home.js')), drift: document.querySelectorAll('.belt .drift').length,
  sat: document.querySelectorAll('.belt .sat').length, specks: document.querySelectorAll('.belt .specks').length,
  speckAnim: (document.querySelector('.belt .specks') && getComputedStyle(document.querySelector('.belt .specks')).animationName),
  tiles: document.querySelectorAll('a.app').length, imgs: document.querySelectorAll('.belt img').length, broken: [...document.querySelectorAll('.belt img')].filter(i => !i.naturalWidth).length, suns: document.querySelectorAll('.belt img[src*="sun-"]').length, todoStatus: document.querySelectorAll('.todo .tn small').length, spinning: [...document.querySelectorAll('.belt .world img')].filter(i => getComputedStyle(i).animationName === 'spin').length})"""
with sync_playwright() as p:
    b = p.chromium.launch()
    for rm, vp, tag in (("no-preference", {"width": 412, "height": 823}, "phone"), ("no-preference", {"width": 1366, "height": 900}, "desktop"), ("reduce", {"width": 412, "height": 823}, "reduce")):
        ctx = b.new_context(viewport=vp, color_scheme="dark", reduced_motion=rm, device_scale_factor=2)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text[:160]))
        if not sign_in(pg): print("sign-in failed"); sys.exit(1)
        pg.goto("https://example.com/home/"); pg.wait_for_timeout(3000)
        pg.locator("#apps-sec").evaluate("e => e.scrollIntoView({block:'start', behavior:'instant'})"); pg.wait_for_timeout(3000)
        cdp = ctx.new_cdp_session(pg); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4}); cdp.send("Performance.enable")
        m = lambda: {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        m0 = m(); pg.wait_for_timeout(10000); m1 = m()
        if rm == "no-preference": pg.screenshot(path=f"D:/scratchpad/nuc/session-2026-12-09/space-junk/live-{tag}.png")
        print(tag, pg.evaluate(JS), "idle%", round((m1["TaskDuration"] - m0["TaskDuration"]) / 10 * 100, 1), "errors", errs[:5])
        ctx.close()
    b.close()
