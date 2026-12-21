"""12-09 afk e: live /home after the Up next patch: card renders, status words only if statuses are mixed, no errors."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
import ticket_shot as ts
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    pg = ctx.new_page(); ts.sign_in(pg); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("https://example.com/home/", wait_until="load"); pg.wait_for_timeout(5000)
    card = pg.locator(".card", has=pg.get_by_text("Up next", exact=True)).first
    me = pg.evaluate("fetch('me.json',{cache:'no-store'}).then(r=>r.json())")
    items = next(c["items"] for c in me["cards"] if c.get("kind") == "todo")
    print("rows:", card.locator(".todo li").count(), "| words shown:", card.locator(".tn small").all_inner_texts(),
          "| status in data:", [i.get("status") for i in items], "| css rule:", "tn small" in pg.content() or
          pg.evaluate("[...document.styleSheets].some(s=>{try{return [...s.cssRules].some(r=>r.cssText.includes('.tn small'))}catch(e){return false}})"),
          "| errors:", errs)
    b.close()
