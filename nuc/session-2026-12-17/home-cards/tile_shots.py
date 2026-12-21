"""Square-tile check (12-17): both themes, phone + desktop, scrolled to the apps."""
import os, sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp, dsf in (("phone", {"width": 390, "height": 844}, 2), ("desk", {"width": 1440, "height": 900}, 1)):
        ctx = b.new_context(viewport=vp, device_scale_factor=dsf); pg = ctx.new_page()
        pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
        pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
        pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
        for t in ("deep-space", "garden"):
            pg.goto("https://example.com/home/"); pg.evaluate(f"localStorage.setItem('home-theme','{t}')")
            pg.goto("https://example.com/home/", wait_until="load"); pg.wait_for_timeout(4500)
            pg.evaluate("document.querySelector('.shelf:nth-of-type(3)')?.scrollIntoView({block:'start'})"); pg.wait_for_timeout(1500)
            pg.screenshot(path=f"{t}-{name}.png")
            print(t, name, pg.evaluate("""() => { const a = [...document.querySelectorAll('.app')]; const sz = new Set(a.map(x => Math.round(x.getBoundingClientRect().width) + 'x' + Math.round(x.getBoundingClientRect().height)));
              const cut = a.filter(x => { const s = x.querySelector('.s'); return s && s.getBoundingClientRect().bottom > x.getBoundingClientRect().bottom + 1; }).map(x => x.querySelector('b').textContent);
              return {sizes: [...sz].slice(0,5), statusCut: cut.slice(0,6), faded: document.querySelectorAll('.app .log.more').length}; }"""))
        ctx.close()
    b.close()
