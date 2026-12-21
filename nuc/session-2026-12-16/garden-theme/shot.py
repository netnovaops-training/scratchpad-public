from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, w, h, s in [("desktop", 1280, 1400, 2), ("phone", 390, 1800, 2)]:
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=s)
        pg.goto("file:///D:/scratchpad/nuc/session-2026-12-16/garden-theme/robin-account.html")
        pg.wait_for_timeout(2500)
        pg.screenshot(path=f"robin-{name}.png", full_page=True)
    b.close()
