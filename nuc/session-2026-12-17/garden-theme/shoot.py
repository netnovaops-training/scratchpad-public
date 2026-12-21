"""Screenshot the local /home copy (site/, served on :8795) in the Garden theme with preview pins.
usage: shoot.py OUTDIR name=query ... [--phone] [--first]   (--first: no saved theme, shows the first-visit picker)"""
import sys, pathlib
from playwright.sync_api import sync_playwright
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
phone = "--phone" in sys.argv; first = "--first" in sys.argv; theme = "garden"
for a in sys.argv:
    if a.startswith("--theme="): theme = a.split("=", 1)[1]
jobs = [a.split("=", 1) for a in sys.argv[2:] if not a.startswith("--")]
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, q in jobs:
        ctx = b.new_context(viewport={"width": 390, "height": 844} if phone else {"width": 1440, "height": 1000},
                            device_scale_factor=2, is_mobile=phone, reduced_motion="reduce")
        if not first: ctx.add_init_script(f"localStorage.setItem('home-theme','{theme}')")
        pg = ctx.new_page()
        pg.goto(f"http://127.0.0.1:8795/?{q}", wait_until="networkidle")
        pg.wait_for_timeout(1500)
        pg.screenshot(path=str(out / f"{name}.png"), full_page="--full" in sys.argv)
        ctx.close()
    b.close()
print("ok")
