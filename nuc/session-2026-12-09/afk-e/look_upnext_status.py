"""12-09 afk e: /home Up next before/after the status-word patch. Signed in, phone, dark + light.
"after" swaps in home.patched.js/css and adds status words to the live (masked) Up next items in the browser only:
a MIXED list (1st In progress, 2nd Closing, rest Next) = the case the patch shows words for. Server unchanged."""
import json
import sys
sys.path.insert(0, "D:/scratchpad/tools")
import ticket_shot as ts
from playwright.sync_api import sync_playwright
D = "D:/scratchpad/nuc/session-2026-12-09/afk-e/"
WORDS = ["In progress", "Closing", "Next", "Next"]


def me_json(route):
    r = route.fetch(); d = r.json()
    for c in d.get("cards", []):
        if c.get("kind") == "todo":
            for it, w in zip(c.get("items", []), WORDS):
                it["status"] = w
    route.fulfill(response=r, body=json.dumps(d), headers={**r.headers, "content-type": "application/json"})


with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme in ("dark", "light"):
        for mode in ("before", "after"):
            ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                                color_scheme=scheme)
            pg = ctx.new_page(); ts.sign_in(pg)
            errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            if mode == "after":
                pg.route("**/home/home.js*", lambda r: r.fulfill(path=D + "home.patched.js", content_type="text/javascript"))
                pg.route("**/home/home.css*", lambda r: r.fulfill(path=D + "home.patched.css", content_type="text/css"))
                pg.route("**/home/me.json*", me_json)
            pg.goto("https://example.com/home/", wait_until="load"); pg.wait_for_timeout(4000)
            card = pg.locator(".card", has=pg.get_by_text("Up next", exact=True)).first
            card.scroll_into_view_if_needed(); card.screenshot(path=D + f"upnext-{mode}-{scheme}.png")
            print(scheme, mode, "smalls:", card.locator(".tn small").all_inner_texts(), "errors:", errs)
            ctx.close()
    b.close()
