"""Signed-in check of the /home and /library text swap (ticket P2-UI-caveman-pass-pages-i-made-shorter), 12-10.
Prints which new lines are visible, which old lines remain, and any page errors. No cookies or values printed."""
import sys

sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright  # noqa: E402
from ticket_shot import sign_in  # noqa: E402

NEW = {"home": ["Allow location for local weather", "Only you and people you allow see this", "Weather: Open-Meteo",
                "Round trip from the NUC over Tailscale, every minute", "the address is never kept"],
       "library": ["books for anyone signed in. Tap one to read it.", "Lending shelf: books people here bought, lent to one reader"]}
OLD = {"home": ["Allow location to see the weather", "Only you and the people you allow", "measured every minute",
                "looked up and dropped", "zero-RPM mode"],
       "library": ["right here, page by page", "lent one reader at a time"]}
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context(viewport={"width": 412, "height": 823}).new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
    print("sign in:", sign_in(pg))
    for page in ("home", "library"):
        pg.goto(f"https://example.com/{page}/", wait_until="domcontentloaded")
        pg.wait_for_timeout(6000)
        t = pg.inner_text("body")
        print(page, "new seen:", [s for s in NEW[page] if s in t], "| new missing:", [s for s in NEW[page] if s not in t])
        print(page, "old still shown:", [s for s in OLD[page] if s in t])
    print("page errors:", errs)
    b.close()
