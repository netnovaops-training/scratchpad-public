"""12-09: /home's new Sign out button: present at the bottom, no CSP block, one press signs this browser out.
Run: pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- <cardart python> this file"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in

with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, name in ((1280, 900, "desk"), (390, 844, "phone")):
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, color_scheme="dark")
        pg = ctx.new_page()
        csp = []
        pg.on("console", lambda m: csp.append(m.text) if "Content Security Policy" in m.text else None)
        assert sign_in(pg), "sign-in failed"
        pg.goto("https://example.com/home/")
        pg.wait_for_timeout(2500)
        btn = pg.locator("footer form.signout button")
        print(name, "button visible:", btn.is_visible(), "text:", btn.inner_text())
        btn.scroll_into_view_if_needed()
        pg.locator("footer").screenshot(path=f"D:/scratchpad/nuc/session-2026-12-09/afk-h/home-signout-{name}.png")
        if name == "phone":
            btn.click()
            pg.wait_for_timeout(3000)
            print("after press:", pg.url)
            pg.goto("https://example.com/home/")
            pg.wait_for_timeout(1500)
            print("then /home ->", pg.url)
        print("CSP messages:", csp or "none")
        ctx.close()
    b.close()
