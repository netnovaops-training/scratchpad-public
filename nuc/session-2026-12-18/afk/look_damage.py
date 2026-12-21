# 12-18 check: hurricane tears ivy heads (patch fades in, petals fly), torn count grows, stays after the weather
# changes back to clear, and a reload restores every head. Preview http://127.0.0.1:8598/living.html (AFK worktree).
from playwright.sync_api import sync_playwright
U = "http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time=day&wx="
J = "(()=>{const f=window.Living&&document.querySelector('#scene');const d=window.__L&&__L.fx.dmg;return null})()"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 720})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("window.__hook=1")
    pg.goto(U + "hurricane"); pg.wait_for_timeout(4000)
    torn = lambda: pg.evaluate("window.gardenSky && window.__dmg ? __dmg.torn.length : -1")
    pg.evaluate("""window.Living && 0""")
    # grab the engine context through the mount promise result exposed by living-screen (L is not global): read fx via the canvas owner
    pg.evaluate("""()=>{ const o = window.LivingPick; return !!o }""")
    for t in range(6):
        pg.wait_for_timeout(5000)
        print(t * 5 + 5, "s torn:", pg.evaluate("Living.ctx.fx.dmg.torn.length + '/' + Living.ctx.fx.dmg.heads.length + ' bits ' + Living.ctx.fx.dmg.bits.length"))
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-18/afk/damage-30s.png")
    pg.evaluate("LivingPick('clear')"); pg.wait_for_timeout(20000)
    print("after clear 20 s torn:", pg.evaluate("Living.ctx.fx.dmg.torn.length + '/' + Living.ctx.fx.dmg.heads.length + ' bits ' + Living.ctx.fx.dmg.bits.length"))
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-18/afk/damage-after-clear.png")
    pg.reload(); pg.wait_for_timeout(4000)
    print("after reload torn:", pg.evaluate("Living.ctx.fx.dmg.torn.length + '/' + Living.ctx.fx.dmg.heads.length + ' bits ' + Living.ctx.fx.dmg.bits.length"))
    print("errors:", errs[:3]); b.close()
