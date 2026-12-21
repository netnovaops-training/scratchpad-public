"""Signed-in pictures of the live /home (12-17 go-live): the two first-visit preview images and check shots.
Run: pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- <cardart python> live_shots.py OUTDIR"""
import os, sys, pathlib
from playwright.sync_api import sync_playwright
from PIL import Image
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1280, "height": 800}); pg = ctx.new_page()
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.locator("input[type=password]").press("Enter"); pg.wait_for_timeout(4000)
    for t in ("deep-space", "garden"):
        pg.goto("https://example.com/home/"); pg.evaluate(f"localStorage.setItem('home-theme','{t}')")
        pg.goto("https://example.com/home/", wait_until="networkidle"); pg.wait_for_timeout(3500)
        if "/auth" in pg.url: sys.exit("sign-in failed")
        pg.screenshot(path=str(out / f"{t}.png"))
        im = Image.open(out / f"{t}.png").convert("RGB").resize((640, 400))
        im.save(out / f"preview-{'garden' if t == 'garden' else 'space'}.webp", "WEBP", quality=70)
        pg.screenshot(path=str(out / f"{t}-full.png"), full_page=True)
    pg.evaluate("localStorage.removeItem('home-theme')"); pg.goto("https://example.com/home/", wait_until="networkidle"); pg.wait_for_timeout(3000)
    pg.screenshot(path=str(out / "first-visit-full.png"), full_page=True)
    errs = []; pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.evaluate("localStorage.setItem('home-theme','garden')"); pg.reload(wait_until="networkidle"); pg.wait_for_timeout(2500)
    print("console errors:", errs[:5]); b.close()
