"""Screenshot the Security spider graphs of one ticket (opens the section), light and dark."""
import sys
from playwright.sync_api import sync_playwright
t, tag = sys.argv[1], sys.argv[2]
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for scheme in ("dark", "light"):
        p = b.new_page(viewport={"width": 390, "height": 844}, color_scheme=scheme)
        p.goto(f"http://127.0.0.1:8770/#t/{t}"); p.wait_for_timeout(2500)
        btn = p.query_selector('#s-secu ~ .peekb, [aria-controls="s-secu"]')
        if btn and btn.is_visible(): btn.click(); p.wait_for_timeout(400)
        el = p.query_selector(".radars")
        if el:
            el.scroll_into_view_if_needed(); el.screenshot(path=f"radar-{tag}-{scheme}.png"); print(scheme, "ok")
        else:
            print(scheme, "no .radars")
        p.close()
    b.close()
