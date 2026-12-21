"""Signed-in check of the Garden critters (2026-12-17): day and night, count sprites/fireflies, screenshot each."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
import ticket_shot

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" else None)
    ticket_shot.sign_in(pg)
    for tag, q in (("day", "?g-date=2027-06-12T11:00"), ("night", "?g-date=2027-06-12T22:30")):
        pg.goto("https://example.com/home/" + q, wait_until="networkidle", timeout=45000)
        pg.evaluate("localStorage.setItem('home-theme','garden'); localStorage.removeItem('home-motion')")
        pg.reload(wait_until="networkidle")
        pg.wait_for_timeout(22000)
        n = pg.evaluate("[document.querySelectorAll('.gcrit').length, document.querySelectorAll('.gfly').length,"
                        " document.querySelectorAll('.gstars i').length, [...document.querySelectorAll('.gcrit')].map(i=>i.src.split('/').pop())]")
        print(tag, "sprites", n[0], "fireflies", n[1], "stars", n[2], n[3])
        pg.screenshot(path=f"D:/scratchpad/nuc/session-2026-12-17/critters/check-{tag}.png")
    print("errors:", [e for e in errs if "cloudflareinsights" not in e and "NAME_NOT_RESOLVED" not in e][:5])
    pg.goto("https://example.com/auth/logout", timeout=20000)
    b.close()
