"""AFK 12-18: sun / moon / warm clouds on the relax preview: evening, morning, night, day (pinned), full frame each."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    for t, wx in (("evening", "clear"), ("morning", "clear"), ("night", "clear"), ("day", "clear")):
        pg.goto(f"http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer&time={t}&wx={wx}"); pg.wait_for_timeout(16000)
        pg.screenshot(path=f"sky-{t}.png")
        print(t, pg.evaluate("(() => { const k = window.gardenSky; return {hour: k.hourV && +k.hourV.toFixed(2), cloud: +k.cloud.toFixed(2)}; })()"))
    print("errors:", errs); b.close()
