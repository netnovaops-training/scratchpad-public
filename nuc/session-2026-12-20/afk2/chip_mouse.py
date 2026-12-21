"""12-20 afk2: after a mouse click on a chip (branch screen.js), the refocused button must not match :focus-visible."""
import re
from playwright.sync_api import sync_playwright
exec(open("D:/scratchpad/nuc/session-2026-12-20/afk2/a11y_test.py").read().split("FOC =")[0].split("from playwright")[1].split("\n", 1)[1])
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 800})
    pg.route(lambda u: "relax.example.com" in u and re.sub(r"^https://relax\.example\.com", "", u).split("?")[0] in FILES, serve)
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(3000); pg.mouse.click(640, 400); pg.wait_for_timeout(1500)
    pg.click("#menuBtn"); pg.click("summary:has-text('TV and picture')"); pg.click("#fit button:nth-child(2)"); pg.wait_for_timeout(500)
    print(pg.evaluate("() => { const e = document.activeElement; return [e.textContent, e.matches(':focus-visible'), e.getAttribute('aria-pressed')]; }"))
