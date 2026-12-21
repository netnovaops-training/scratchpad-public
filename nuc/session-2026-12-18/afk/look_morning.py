"""AFK 12-18: Choose weather -> Time morning reaches the Outside frame (data-time morning, sun low in the east)."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto("http://127.0.0.1:8598/"); pg.evaluate("localStorage.setItem('screen.v1', JSON.stringify({mode: 'pinned', season: 'spring', time: 'morning', wx: 'clear'}))")
    pg.reload(); pg.wait_for_timeout(12000)
    print("select options:", pg.eval_on_selector_all("#pTime option", "o => o.map(x => x.value)"), "value:", pg.input_value("#pTime"))
    print("frame src:", pg.get_attribute("#outside", "src"))
    print("frame time:", pg.frame_locator("#outside").locator("#scene").get_attribute("data-time"), "corner:", pg.inner_text("#cond"))
    print("errors:", errs); b.close()
