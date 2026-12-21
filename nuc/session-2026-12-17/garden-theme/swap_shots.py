"""Theme-swap check (12-17): app tiles after Space -> Garden click vs a fresh Garden load, and Garden -> Space."""
import os, sys, pathlib, json
from playwright.sync_api import sync_playwright
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
JS = """() => [...document.querySelectorAll('main .app')].slice(0,8).map(a => {
  const im = a.querySelector('.glyph img'); const m = a.querySelector('.mood');
  return [a.querySelector('b')?.textContent, im ? im.src.split('/wall/')[1] : 'sprite',
          (getComputedStyle(a).getPropertyValue('--art')||'').split('/wall/')[1]?.slice(0,40) || '-', m ? m.textContent : ''];})"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
    def shot(tag):
        pg.evaluate("document.querySelector('main .app')?.scrollIntoView({block:'center'})"); pg.wait_for_timeout(2500)
        pg.screenshot(path=str(out / f"{tag}.png")); print(tag, json.dumps(pg.evaluate(JS))[:900])
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:120])); pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:120]))
    pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','deep-space')")
    pg.goto("https://example.com/home/", wait_until="networkidle"); shot("1-space-fresh")
    pg.click(".tpill[data-t=garden]"); pg.wait_for_timeout(3000); shot("2-space-to-garden")
    pg.goto("https://example.com/home/", wait_until="networkidle"); shot("3-garden-fresh")
    pg.click(".tpill[data-t='deep-space']"); pg.wait_for_timeout(3000); shot("4-garden-to-space")
    print("errors:", errs[:6]); b.close()
