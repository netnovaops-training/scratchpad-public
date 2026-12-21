"""Screenshot a saved render of the Garden for All library page at 390 and 1440 wide.
Usage: python garden_shot.py <html file> <out prefix>
Covers and photos are relative links that need the sign-in, so they show as empty boxes here;
the layout (spacing between book cards) is what this checks."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

html, prefix = Path(sys.argv[1]).resolve(), sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for w in (390, 1440):
        pg = b.new_page(viewport={"width": w, "height": 1400})
        pg.goto(html.as_uri())
        pg.wait_for_timeout(800)
        # measure the real space between the first two cards in the first shelf
        gap = pg.evaluate("""() => { const c=[...document.querySelectorAll('.shelf')[0].children];
            const a=c[0].getBoundingClientRect(), b=c[1].getBoundingClientRect();
            return {colgap: Math.round(b.left-a.right), rowgap: Math.round(b.top-a.bottom)}; }""")
        print(w, gap)
        pg.screenshot(path=f"{prefix}-{w}.png", full_page=False)
    b.close()
