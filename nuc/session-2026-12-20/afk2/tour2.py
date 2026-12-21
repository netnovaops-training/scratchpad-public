"""12-20 afk2: relax after Start: phone + desktop; open Settings, screenshot, list its controls; keyboard tab order;
reduced motion load. Usage: tour2.py"""
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk2/"
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, kw in (("phone", p.devices["Pixel 7"]), ("desktop", {"viewport": {"width": 1600, "height": 900}})):
        ctx = b.new_context(**kw); pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(5000)
        pg.mouse.click(kw.get("viewport", {"width": 412})["width"] // 2 if "viewport" in kw else 200, 450); pg.wait_for_timeout(2500)
        pg.screenshot(path=f"{OUT}t2-{name}-started.png")
        st = pg.get_by_role("button", name="Open settings"); st.click(); pg.wait_for_timeout(1500)
        pg.screenshot(path=f"{OUT}t2-{name}-settings.png", full_page=False)
        print(name, "settings controls", pg.evaluate("() => [...document.querySelectorAll('dialog[open] *, .settings *, [role=dialog] *')].filter(e => /^(BUTTON|SELECT|INPUT|A|LABEL|H2|H3|LEGEND)$/.test(e.tagName) && e.offsetParent).map(e => e.tagName[0] + ':' + (e.getAttribute('aria-label') || e.textContent || e.value || '').trim().replace(/\\s+/g, ' ').slice(0, 40)).slice(0, 90)"))
        print(name, "errors", errs); ctx.close()
