"""explain.py - sign in (same pass-cli env as loopcrawl.py), open each page in PAGES and print the markup of anchors
whose href normalizes to TARGETS[page]. Prints outerHTML (first 300 chars) and the nearest script-built parent id/class.
Signs out at the end. No credential is printed."""
import os, sys
from playwright.sync_api import sync_playwright
PAGES = {"https://example.com/jason/notes/": ["/jason", "/jason/"],
         "https://example.com/home": ["/home"],
         "https://example.com/jason/notes/todo/": ["/jason/notes/todo", "/jason/notes/todo/"]}
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.goto("https://example.com/auth/?next=/start"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.locator("input[type=password]").press("Enter"); pg.wait_for_timeout(4000)
    for url, tg in PAGES.items():
        pg.goto(url); pg.wait_for_timeout(1500)
        out = pg.evaluate("""tg => [...document.querySelectorAll('a[href]')].filter(a => tg.includes(new URL(a.href).pathname))
            .map(a => { let p = a.parentElement, c = []; for (let i = 0; i < 3 && p; i++, p = p.parentElement) c.push(p.tagName + (p.id ? '#' + p.id : '') + (p.className && typeof p.className === 'string' ? '.' + p.className.split(' ').join('.') : ''));
              return a.outerHTML.slice(0, 300) + '  IN ' + c.join(' < '); })""", tg)
        print("==", url); [print("  ", x) for x in out]
    pg.goto("https://example.com/auth/logout"); b.close()
