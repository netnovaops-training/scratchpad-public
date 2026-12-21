from playwright.sync_api import sync_playwright
body = open("C:/tmp/h8/404.html", encoding="utf-8").read()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for scheme in ("dark", "light"):
        for w in (320, 1366):
            c = b.new_context(viewport={"width": w, "height": 760}, color_scheme=scheme)
            c.route("https://example.com/nope-404-test", lambda r: r.fulfill(status=404, body=body, content_type="text/html"))
            p = c.new_page(); p.goto("https://example.com/nope-404-test", wait_until="load"); p.wait_for_timeout(600)
            ov = p.evaluate("document.documentElement.scrollWidth > innerWidth")
            p.screenshot(path=f"C:/tmp/h8/404-{scheme}-{w}.png"); print(scheme, w, "sideways", ov); c.close()
    b.close()
