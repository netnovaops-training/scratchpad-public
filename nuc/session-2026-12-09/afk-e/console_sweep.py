"""12-09 afk e: console errors + failed requests (4xx/5xx, blocked) on the busiest signed-in pages, phone size.
Read-only: GET page loads only. Pages = the top of Caddy's last-24h list (no API paths)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
import ticket_shot as ts
from playwright.sync_api import sync_playwright
PAGES = ["/", "/home/", "/tickets/", "/jason/notes/", "/grafana/", "/audiobookshelf/", "/learning/casey/",
         "https://tandoor.example.com/"]
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    pg = ctx.new_page(); ts.sign_in(pg)
    for path in PAGES:
        url = path if path.startswith("http") else "https://example.com" + path
        errs, bad = [], []
        pg.on("console", h1 := (lambda m: errs.append(m.text[:140]) if m.type == "error" else None))
        pg.on("response", h2 := (lambda r: bad.append(f"{r.status} {r.url[:110]}") if r.status >= 400 else None))
        pg.on("requestfailed", h3 := (lambda r: bad.append(f"FAILED {r.failure} {r.url[:100]}")))
        try:
            pg.goto(url, wait_until="load", timeout=30000); pg.wait_for_timeout(5000)
        except Exception as e:  # noqa: BLE001
            errs.append(f"goto: {type(e).__name__}")
        print(f"== {path} -> {pg.url[:70]}")
        for x in sorted(set(errs)): print("   console:", x)
        for x in sorted(set(bad)): print("   net:", x)
        pg.remove_listener("console", h1); pg.remove_listener("response", h2); pg.remove_listener("requestfailed", h3)
    b.close()
