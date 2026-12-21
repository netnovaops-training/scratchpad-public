"""12-19: relax scene picks weather in place (LivingPick) - no reload, wind rises, 0 errors; .tint.season scoped."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1280, "height": 720}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:160]))
    sign_in(pg)
    pg.goto("https://relax.example.com/living.html?scene=ivy-pond&wx=clear", wait_until="networkidle")
    pg.wait_for_timeout(8000); print("have", pg.evaluate("[!!window.gardenSky, !!window.LivingPick, !!window.Living, [...document.scripts].map(s=>s.src.split(\"/\").pop()).join(\" \")]"), errs)
    pg.evaluate("window.__mark = 1")
    print("before tw", pg.evaluate("gardenSky.tw"), "weather", pg.evaluate("document.querySelector('[data-weather]').dataset.weather"))
    print("pick hurricane ->", pg.evaluate("LivingPick('hurricane')"))
    pg.wait_for_timeout(4000)
    print("after tw", pg.evaluate("gardenSky.tw"), "same page", pg.evaluate("window.__mark === 1"))
    print("tint.season rule:", pg.evaluate("[...document.styleSheets].flatMap(s=>{try{return [...s.cssRules]}catch(e){return []}}).map(r=>r.selectorText).filter(t=>t&&/season/.test(t)).slice(0,3)"))
    pg.screenshot(path="D:/scratchpad/nuc/session-2026-12-19/livingpick-hurricane.png")
    print("errors", errs)
