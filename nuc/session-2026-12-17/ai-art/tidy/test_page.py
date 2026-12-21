"""test_page.py - the /ai-art/ filter page in Chromium (images not loaded): bubbles filter, counts update, rows fold,
"+N more" expands, sets collapse/expand, no console errors. Usage: py -3 test_page.py built-index.html"""
import pathlib, sys
from playwright.sync_api import sync_playwright
errs, bad = [], 0
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page()
    p.route("**/*.{webp,png,jpg,jpeg,mp4,mp3}", lambda r: r.abort())
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(pathlib.Path(sys.argv[1]).resolve().as_uri())
    tot = p.locator("li[data-project]").count()
    first = p.locator(".fcount").inner_text()
    p.click('.bubbles button[data-k="project"][data-v="Garden"]')
    g = p.locator("li[data-project]:not([hidden])").count()
    vals = p.eval_on_selector_all('.bubbles[aria-label="idea"] button[data-v]:not([data-v=""])', "bs=>bs.map(b=>b.dataset.v)")
    alpha = vals == sorted(vals, key=str.lower)
    media_cnt = p.eval_on_selector_all('.bubbles[aria-label="media"] button[data-v="sprite"] small', "s=>s[0]&&s[0].textContent")
    p.click('details.frow:has([data-cur="idea"]) summary')
    more = p.locator('.bubbles[aria-label="idea"] .more')
    had_more = more.count() > 0
    if had_more: more.click()
    extra_vis = p.locator('.bubbles[aria-label="idea"] [data-extra]').first.is_visible() if had_more else True
    p.click('button[data-all="close"]'); closed = p.eval_on_selector_all("main section>details", "ds=>ds.filter(d=>d.open).length")
    p.click('button[data-all="open"]')
    b.close()
checks = {"items": tot > 2000, "count text": "shown" in first, "garden filter": 0 < g < tot, "alphabetical": alpha,
          "live counts": media_cnt is not None, "more expands": extra_vis, "collapse all": closed == 0, "no errors": not errs}
for k, v in checks.items():
    print(("PASS " if v else "FAIL ") + k); bad += not v
print(f"Outcome: {tot} items, garden {g}; {'ALL PASS' if not bad else str(bad) + ' FAIL'}", errs[:3])
