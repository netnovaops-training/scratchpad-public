"""live_check.py - sign in (pass-cli run env, like loops/loopcrawl.py), open https://example.com/home-beta/,
print theme + page errors + failed requests, shoot phone + desktop dark, sign out. No credential is printed."""
import os, sys
from playwright.sync_api import sync_playwright
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(color_scheme="dark"); pg = ctx.new_page()
    pg.goto("https://example.com/auth/?next=/home-beta/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.locator("input[type=password]").press("Enter"); pg.wait_for_timeout(4000)
    errs, bad = [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("response", lambda r: bad.append(f"{r.status} {r.url.split('?')[0]}") if r.status >= 400 else None)
    for name, vp in (("phone", {"width": 390, "height": 844}), ("desk", {"width": 1366, "height": 900})):
        pg.set_viewport_size(vp); pg.goto("https://example.com/home-beta/"); pg.wait_for_timeout(3000)
        print(name, pg.url.split("?")[0], "theme", pg.evaluate("document.documentElement.dataset.theme"),
              "pills", pg.locator(".tpill").count(), "cards", pg.locator(".apps > li").count(), "decos", pg.locator(".deco").count(), "belt", pg.locator(".belt .drift").count(), "art", pg.locator(".app[data-art]").count(), "wx", pg.eval_on_selector_all("#bento .where", "x => x.map(e => e.textContent)"))
        pg.screenshot(path=f"{OUT}/live-{name}.png")
    print("page errors:", errs or "none"); print("failed requests:", bad or "none")
    pg.goto("https://example.com/auth/logout"); b.close()
