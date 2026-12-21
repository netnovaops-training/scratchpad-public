"""t4c.py - browser check of the finished part 4 (2026-12-07): /tickets/ = table view, part 4c counters, /tickets/stats,
case view. Live todo_api through `ssh -L 18788:127.0.0.1:8788` (owner header added the way Caddy's forward_auth does);
/tickets/... is mapped to the server's own paths, as Caddy's handle_path strip does. Read-only: no note, no upload.
Chromium + WebKit, 390 and 1280 wide: page loads, its data renders, no sideways scroll, no JS errors."""
import sys
from playwright.sync_api import sync_playwright

BASE = "http://example.test"
UP = "http://127.0.0.1:18788"
PAGES = [("/tickets/", "table rows", "#rows tr, .row, tbody tr"),
         ("/tickets/stats", "work by page", "main li, main tr, main .dom"),
         ("/tickets/t/418", "case with work counters", "#tabs [role=tab]")]
fails = 0


def handler(route):
    url = route.request.url
    if url.startswith(BASE + "/tickets"):
        path = url[len(BASE) + len("/tickets"):] or "/"
        r = route.fetch(url=UP + path, headers={**route.request.headers, "X-Auth-Email": "user1@example.com"})
        route.fulfill(response=r)
    else:
        route.abort()


with sync_playwright() as p:
    for eng in ("chromium", "webkit"):
        b = getattr(p, eng).launch()
        for w, h in ((390, 844), (1280, 900)):
            ctx = b.new_context(viewport={"width": w, "height": h})
            pg = ctx.new_page()
            pg.route("**/*", handler)
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            for path, what, sel in PAGES:
                pg.goto(BASE + path)
                try:
                    pg.locator(sel).first.wait_for(timeout=15000)
                    n = pg.locator(sel).count()
                except Exception as e:  # noqa: BLE001
                    n = 0
                    errs.append(f"{what}: nothing rendered ({type(e).__name__})")
                extra = ""
                if path.startswith("/tickets/t/"):
                    extra = " work-strip=" + str(pg.get_by_text("Work so far").count())
                sw = pg.evaluate("document.documentElement.scrollWidth")
                ok = n > 0 and sw <= w + 1 and not errs
                fails += not ok
                print(f"{'PASS' if ok else 'FAIL'} {eng} {w} {path}: {n} {what}, scrollWidth {sw}{extra}"
                      + (f" errors {errs}" if errs else ""))
                errs.clear()
            ctx.close()
        b.close()
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
