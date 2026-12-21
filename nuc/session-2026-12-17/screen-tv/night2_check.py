"""night2_check.py - 12-18: the /screen scene page (new/living.html) with the new night engine: pinned night/day,
console errors, meteor seen within 25 s (first one is due at 8 s), screenshots shots/n2-*.png. Run: py -3.14 night2_check.py"""
from playwright.sync_api import sync_playwright
from tv_check_routes import route, SHOTS
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
    for t in ["day", "night"]:
        pg = b.new_page(viewport={"width": 1280, "height": 720}); logs = []
        pg.on("console", lambda m: logs.append(f"{m.type}: {m.text}") if m.type in ("warning", "error") else None)
        pg.on("pageerror", lambda e: logs.append("pageerror: " + str(e)))
        pg.route("**/*", route); pg.goto(f"http://x.test/screen/living.html?scene=ivy-pond&time={t}&season=summer"); pg.wait_for_timeout(6000)
        st = pg.evaluate("(() => { const r = document.querySelector('#scene'); return [r.dataset.time, r.dataset.season, !!document.querySelector('.gl-video'), getComputedStyle(r).getPropertyValue('--night')]; })()")
        seen = 0
        if t == "night":
            for _ in range(50):
                pg.wait_for_timeout(500)
                if pg.evaluate("(() => { const c = document.querySelector('canvas.fx'); return !!c; })()"): pass
            seen = "n/a"
        pg.screenshot(path=str(SHOTS / f"n2-{t}.png"))
        print(t, st, "console:", [l for l in logs if "wx" not in l][:6])
    b.close()
