"""check_install.py - signed-in phone check of the Novashare install bar (12-18): bar present under the title,
text shown, CSP/console errors listed. Headless Chromium does not fire beforeinstallprompt, so this shows the
Android fallback steps; a Brave run is faked by adding navigator.brave. Screenshots: install-android.png, install-brave.png."""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, brave in (("android", False), ("brave", True)):
        ctx = b.new_context(**p.devices["Pixel 7"]); pg = ctx.new_page(); errs = []
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:400]))
        if brave: pg.add_init_script("navigator.brave = { isBrave: () => Promise.resolve(true) };")
        sign_in(pg); pg.goto("https://drop.example.com/", wait_until="load"); pg.wait_for_timeout(3500)
        print(name, "bar:", pg.locator(".ns-install").count(), "|", pg.locator(".ns-install").inner_text().replace("\n", " / ")[:300] if pg.locator(".ns-install").count() else "")
        print(name, "greet:", pg.inner_text("p.sub")[:60].replace("@", " at ")); print(name, "errors:", [e for e in errs if "cloudflareinsights" not in e] or "none")
        pg.screenshot(path=f"install-{name}.png"); ctx.close()
    b.close()
