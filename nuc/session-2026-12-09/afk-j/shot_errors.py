"""afk run j: phone shots of the live 404 page (CSP fixed) and the resting page, light + dark (public pages)."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for scheme in ("dark", "light"):
        c = b.new_context(viewport={"width": 390, "height": 844}, color_scheme=scheme)
        p = c.new_page(); errs = []
        p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        p.goto("https://example.com/nope-shot-404", wait_until="networkidle"); p.screenshot(path=f"err404-{scheme}.png")
        p.goto("https://example.com/resting.html", wait_until="networkidle"); p.screenshot(path=f"resting-{scheme}.png")
        bg = p.evaluate("getComputedStyle(document.body).backgroundColor")
        print(scheme, "console errors:", len(errs), "| body bg:", bg)
        c.close()
    b.close()
