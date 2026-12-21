"""Live check of tour.example.com/capital/ in chromium and webkit (iPhone 13)."""
import json
from playwright.sync_api import sync_playwright
out = {}
with sync_playwright() as p:
    for name, bt, kw in [("chromium", p.chromium, {}), ("webkit-iphone", p.webkit, p.devices["iPhone 13"])]:
        b = bt.launch(); pg = b.new_context(**kw).new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto("https://tour.example.com/capital/#support"); pg.wait_for_timeout(4000)
        r = {"load": pg.text_content("#s-load"), "tabs": pg.evaluate("[...document.querySelectorAll('[role=tab]')].map(t=>t.textContent)"),
             "hscroll": pg.evaluate("document.documentElement.scrollWidth > innerWidth")}
        pg.click("#t-week"); pg.wait_for_timeout(800); r["weekVisible"] = pg.is_visible("#spin")
        pg.click("#race-pause"); r["paused"] = pg.get_attribute("#race-pause", "aria-pressed")
        if name == "webkit-iphone": pg.screenshot(path="live-iphone.png")
        r["errors"] = errs; out[name] = r; b.close()
print(json.dumps(out, indent=1))
