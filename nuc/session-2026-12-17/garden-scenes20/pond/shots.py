"""shots.py - Garden Live check (12-17): open the preview, flip season/time/weather combos, save screenshots,
report console errors. Usage: py -3 shots.py URL OUTDIR"""
import sys
from playwright.sync_api import sync_playwright
url, out = sys.argv[1], sys.argv[2]
combos = [("summer", "day", "sun"), ("summer", "evening", "calm"), ("summer", "night", "calm"), ("autumn", "day", "partly"),
          ("spring", "morning", "breeze"), ("summer", "day", "rain"), ("autumn", "day", "wind"), ("winter", "day", "snow")]
errs = []
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 1280, "height": 800})
    p.on("console", lambda m: m.type == "error" and errs.append(m.text)); p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(url); p.wait_for_timeout(2500)
    for s, t, w in combos:
        for k, v in (("season", s), ("time", t), ("weather", w)):
            p.click(f'button[data-k="{k}"][data-v="{v}"]')
        p.wait_for_timeout(2500)
        p.screenshot(path=f"{out}/{s}-{t}-{w}.png")
    b.close()
print("Outcome: shots", len(combos), "errors", len(errs), " | ".join(errs[:5]))
