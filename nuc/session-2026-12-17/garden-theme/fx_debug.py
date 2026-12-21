"""12-17 debug: why the sky layer (stars/aurora) is not visible."""
import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    pg.goto("https://example.com/auth/?next=/home/", timeout=90000); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
    pg.goto("https://example.com/home/"); pg.evaluate("localStorage.setItem('home-theme','garden')")
    pg.goto("https://example.com/home/?g-scene=alaska-winter-night&g-date=2026-12-10T22:30&g-wx=clear&g-aurora=1", wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(6000)
    print(pg.evaluate("""() => { const f = document.querySelector('.gskyfx'); if (!f) return {none: [...document.querySelectorAll('.gscene')].map(e => [...e.children].map(c => c.className))}; const cs = getComputedStyle(f), r = f.getBoundingClientRect();
      const s = document.querySelector('.gsky'), ss = getComputedStyle(s);
      return {mask: cs.maskImage || cs.webkitMaskImage, msize: cs.maskSize, rect: [r.width, r.height], z: cs.zIndex, vis: cs.visibility, disp: cs.display,
        var: f.style.getPropertyValue('--skymask'), skyZ: ss.zIndex, skyPos: ss.position, order: [...f.parentNode.children].map(e => e.className),
        au: getComputedStyle(document.querySelector('.gaurora i')).opacity, star: getComputedStyle(document.querySelector('.gstars i')).display}; }"""))
    b.close()
