"""12-19 AFK #7: Choose weather -> Pollen high reaches the Outside scene (iframe src + root data-pollen); keyboard reachable."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1280, "height": 800}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
    sign_in(pg)
    pg.goto("https://relax.example.com/", wait_until="networkidle")
    st = pg.locator("#start")
    if st.is_visible(): st.click()
    pg.wait_for_timeout(1500)
    pg.locator("#menuBtn").click()
    pg.locator("summary", has_text="Weather").click()
    pg.locator("#wxmode button", has_text="Choose weather").click()
    pg.select_option("#pPollen", "high")
    pg.wait_for_timeout(6000)
    src = pg.locator("#outside").get_attribute("src") or ""
    print("iframe src has pollen:", "&pollen=high" in src, "| src:", src[:140])
    fr = pg.frame_locator("#outside")
    print("scene data-pollen:", pg.frames[1].evaluate("document.querySelector('[data-pollen]')?.dataset.pollen") if len(pg.frames) > 1 else "no frame")
    print("label:", pg.locator("label:has(#pPollen)").inner_text())
    pg.locator("#pinned").screenshot(path="D:/scratchpad/nuc/session-2026-12-19/pollen-pick.png")
    pg.select_option("#pPollen", "auto"); pg.wait_for_timeout(500)
    pg.locator("#wxmode button", has_text="Live weather").click()
    print("errors", errs)
