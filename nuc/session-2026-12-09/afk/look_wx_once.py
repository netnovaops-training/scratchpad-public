"""12-09 afk: after patch_wx_where_once.py, the weather card without a forecast says "where you are" once;
with a forecast it keeps its "Weather where you are" sub-line."""
import sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, "D:/scratchpad/tools")
import ticket_shot as ts
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-09/afk/"
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, perms in (("ask", []), ("forecast", ["geolocation"])):
        ctx = b.new_context(viewport={"width": 412, "height": 823}, device_scale_factor=1, color_scheme="dark",
                            permissions=perms, geolocation={"latitude": 36.17, "longitude": -115.14})
        pg = ctx.new_page()
        errs = []
        pg.on("requestfailed", lambda r: errs.append("FAILED " + r.url.split("?")[0]))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        ts.sign_in(pg)
        pg.goto("https://example.com/home/", wait_until="load", timeout=45000)
        pg.wait_for_timeout(5000)
        card = pg.locator(".card").first
        t = card.inner_text()
        print(name, "| where-you-are count:", t.lower().count("where you are"), "|", t[:140].replace("\n", " / "))
        card.screenshot(path=OUT + f"wxonce-{name}.png")
        print("  console errors:", [e for e in errs ][:3])
        ctx.close()
    b.close()
