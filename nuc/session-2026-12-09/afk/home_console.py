"""12-09 afk: every failed request and console error on /home, signed in (phone size)."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
import ticket_shot as ts
from playwright.sync_api import sync_playwright
url = sys.argv[1] if len(sys.argv) > 1 else "https://example.com/home/"
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context(viewport={"width": 412, "height": 823}, is_mobile=True).new_page()
    print("signed in:", ts.sign_in(pg))
    bad, errs, n = [], [], [0]
    pg.on("requestfailed", lambda r: bad.append(f"FAILED {r.failure} {r.url[:110]}"))
    pg.on("response", lambda r: (n.__setitem__(0, n[0] + 1), r.status >= 400 and bad.append(f"{r.status} {r.url[:110]}")))
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:140]))
    pg.goto(url, wait_until="load", timeout=45000); pg.wait_for_timeout(8000)
    print("responses:", n[0])
    for x in bad: print(x)
    for e in errs: print("console:", e)
    b.close()
