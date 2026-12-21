"""Thumbnails for the Garden picture chooser (garden/style-scene.webp, style-layers.webp; 160x67 shown, drawn 2x)."""
import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
    pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','garden')")
    for m in ("scene", "layers"):
        pg.goto(f"https://example.com/home/?g-mode={m}&g-region=east&g-date=2026-06-15T12:00", wait_until="networkidle"); pg.wait_for_timeout(3500)
        pg.evaluate("document.querySelectorAll('.top .wrap, .gcrit, .crit').forEach(e => e.style.visibility='hidden')")
        pg.screenshot(path=f"style-{m}.png", clip={"x": 0, "y": 0, "width": 1440, "height": 603})
    b.close()
