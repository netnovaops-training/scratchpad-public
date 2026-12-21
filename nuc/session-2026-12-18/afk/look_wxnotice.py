# 12-18 check: Choose weather clear -> hurricane changes the weather in place (no frame reload), the OSD shows
# HURRICANE n% rising to "here", gale/wind/rain ease up (no jump). Preview http://127.0.0.1:8598 (AFK worktree).
from playwright.sync_api import sync_playwright
import json
S = {"mode": "pinned", "season": "summer", "time": "day", "wx": "clear", "wall": "live", "chan": "outside:ivy-pond"}
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 720})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:8598/index.html"); pg.evaluate(f"localStorage.setItem('screen.v1', JSON.stringify({json.dumps(S)}))")
    pg.goto("http://127.0.0.1:8598/index.html"); pg.wait_for_timeout(1500)
    if pg.locator("#start").is_visible(): pg.click("#start")
    pg.wait_for_timeout(6000)
    fr = lambda: pg.frame_locator("#outside")
    pg.evaluate("document.getElementById('outside').contentWindow.__mark = 1")   # survives only if the frame does not reload
    pg.evaluate("(()=>{const s=document.getElementById('pWx'); s.value='hurricane'; s.dispatchEvent(new Event('change',{bubbles:true})); s.dispatchEvent(new Event('input',{bubbles:true}))})()")
    for t in range(0, 26, 2):
        r = pg.evaluate("""()=>{const w=document.getElementById('outside').contentWindow, k=w.gardenSky, o=document.getElementById('osd');
          const row=o.querySelector('.osd-row[data-kind=wx]');
          return {mark:w.__mark, src:document.getElementById('outside').getAttribute('src').slice(-30), gale:+k.gale.toFixed(2), wind:+k.wind.toFixed(2), rain:+k.rain.toFixed(2),
            settle:+k.settle().toFixed(2), osd:o.classList.contains('show'), label:row&&row.querySelector('.osd-label').textContent, num:row&&row.querySelector('.osd-num').textContent}}""")
        print(t, r)
        if t == 8: pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-18/afk/wxnotice-8s.png")
        pg.wait_for_timeout(2000)
    print("errors:", errs[:3]); b.close()
