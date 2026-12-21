"""t2.py - smoke test of both city previews: slot odds, filters, sort pills, menus (2026-11-28)."""
from playwright.sync_api import sync_playwright
import pathlib, collections
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    for f in ("vegas-slot-week", "capital-week"):
        html = pathlib.Path(f + ".html").read_text(encoding="utf-8")
        pathlib.Path("pv-" + f + ".html").write_text('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>' + html + "</body></html>", encoding="utf-8")
        pg = b.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
        pg.on("pageerror", lambda e: errs.append(f + ": " + str(e)))
        pg.goto(pathlib.Path("pv-" + f + ".html").resolve().as_uri()); pg.wait_for_timeout(500)
        cats = collections.Counter()
        for _ in range(60):
            pg.click("#spin"); cats[pg.locator("#r0 .cell").last.inner_text()] += 1
        print(f, "60 pulls:", dict(cats))
        print("  start:", pg.inner_text("#count"))
        pg.click('#f-when [data-k="weekend"]'); print("  Fri-Sun:", pg.inner_text("#count"))
        print("  disabled pills:", pg.locator(".pill:disabled").count())
        pg.click("#see"); pg.wait_for_timeout(300)
        print("  list top after See:", round(pg.evaluate("document.getElementById('list').getBoundingClientRect().top")))
        pg.click('#sortby [data-g="area"]'); print("  sort hint:", pg.inner_text("#sorthint"), "| first group:", pg.locator("#list h3").first.inner_text())
        print("  tabs:", pg.locator("#tabs").inner_text().replace("\n", " | "))
        for sec in ("deals", "landmarks", "black"):
            if pg.locator(f'#tabs [data-sec="{sec}"]').count():
                pg.click(f'#tabs [data-sec="{sec}"]'); print("  ", sec, "->", pg.locator("#subtabs").inner_text().replace("\n", " | "), "| cards", pg.locator("#olist .ev").count())
        print("  scroll:", pg.evaluate("document.documentElement.scrollWidth"))
        if f == "vegas-slot-week":
            pg.locator("#f-for").scroll_into_view_if_needed(); pg.screenshot(path="shot-filters2.png")
    b.close()
print("errors", errs)
