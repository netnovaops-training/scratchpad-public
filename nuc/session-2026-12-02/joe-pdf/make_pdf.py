"""Render joe.html to Joe-invite.pdf (Letter, backgrounds on) and a PNG per page for a visual check. 2026-12-02."""
from pathlib import Path
from playwright.sync_api import sync_playwright
here = Path(__file__).parent
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 816, "height": 1056})
    pg.goto((here / "joe.html").as_uri())
    pg.pdf(path=str(here / "Joe-invite.pdf"), format="Letter", print_background=True)
    for i, s in enumerate(pg.locator("section.page").all(), 1):
        s.screenshot(path=str(here / f"page{i}.png"))
    b.close()
print("ok")
