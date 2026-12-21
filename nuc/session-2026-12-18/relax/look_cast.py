"""12-18 relax Cast checks (signed-out): sender page CSP/errors + Audio only; /cast/ receiver page look."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width": 1600, "height": 900})
    errs = []; pg.on("console", lambda m: errs.append(m.text[:150]) if m.type == "error" and "cloudflareinsights" not in m.text and "inline script" not in m.text else None); pg.on("pageerror", lambda e: errs.append("PAGE " + str(e)[:150]))
    pg.goto("https://relax.example.com/?c=2"); pg.wait_for_timeout(2500); pg.click("#start"); pg.wait_for_timeout(5000)
    print("sender: cast api", pg.evaluate("!!(window.cast && cast.framework)"), "| buttons", pg.locator(".castBtn").count())
    pg.click("#menuBtn"); pg.click("summary:has-text('Sound and music')"); pg.check("#audOnly"); pg.wait_for_timeout(1500)
    print("audio only: frame hidden", pg.evaluate("document.getElementById('outside').hidden"), "| radio", pg.evaluate("!document.getElementById('radio').paused"))
    pg.uncheck("#audOnly"); pg.wait_for_timeout(1000); print("back: frame hidden", pg.evaluate("document.getElementById('outside').hidden"))
    print("sender errors", errs[:6]); errs.clear()
    r = b.new_page(viewport={"width": 1280, "height": 720}); r.on("pageerror", lambda e: errs.append("PAGE " + str(e)[:150])); r.on("console", lambda m: errs.append(m.text[:150]) if m.type == "error" and "cloudflareinsights" not in m.text and "inline script" not in m.text else None)
    r.goto("https://relax.example.com/cast/?c=2"); r.wait_for_timeout(9000)
    print("receiver: body.cast", r.evaluate("document.body.classList.contains('cast')"), "| start gone", r.evaluate("!document.getElementById('start')"), "| frame", r.evaluate("document.getElementById('outside').getAttribute('src')"))
    r.screenshot(path="cast-receiver.png"); print("receiver errors", errs[:6]); b.close()
