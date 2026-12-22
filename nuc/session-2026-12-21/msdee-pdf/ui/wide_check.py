"""Which elements are wider than a 412px phone (home, find results, viewer)? 12-21 AFK."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
JS = """() => { const W = innerWidth, out = [];
  for (const e of document.querySelectorAll('body *')) { const r = e.getBoundingClientRect();
    if (r.right > 413 && r.width > 0) out.push((e.id ? '#' + e.id : e.tagName.toLowerCase() + '.' + [...e.classList].join('.')) + ' ' + Math.round(r.left) + '-' + Math.round(r.right)); }
  return [document.documentElement.scrollWidth, W, out.slice(0, 12)]; }"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 900}, is_mobile=True, has_touch=True)
    pg = ctx.new_page(); assert sign_in(pg)
    pg.goto("https://msdee.example.com/", wait_until="load"); pg.wait_for_timeout(2500)
    print("home:", pg.evaluate(JS))
    pg.fill("#findq", "va"); pg.keyboard.press("Enter"); pg.wait_for_selector(".hit", timeout=20000); pg.wait_for_timeout(800)
    print("results:", pg.evaluate(JS))
    pg.locator(".hit").first.click(); pg.wait_for_selector("#viewer[open]", timeout=20000); pg.wait_for_timeout(1500)
    print("viewer:", pg.evaluate(JS))
    b.close()
