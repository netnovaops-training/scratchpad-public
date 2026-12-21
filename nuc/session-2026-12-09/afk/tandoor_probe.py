"""12-09: where does a signed-in browser end up when it opens Tandoor? Prints each hop, the final URL and title."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
import ticket_shot as ts
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context(viewport={"width": 1280, "height": 900}).new_page()
    hops = []
    pg.on("response", lambda r: hops.append((r.status, r.url[:110])) if r.request.is_navigation_request() else None)
    print("signed in:", ts.sign_in(pg))
    hops.clear()
    pg.goto(sys.argv[1], wait_until="load", timeout=45000)
    pg.wait_for_timeout(2000)
    for h in hops:
        print(*h)
    print("FINAL", pg.url[:120], "|", pg.title())
    print(pg.inner_text("body")[:300].replace("\n", " / "))
    b.close()
