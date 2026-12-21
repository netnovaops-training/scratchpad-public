"""Open tickets in the local copy; report whether the full ticket loaded and the first Facts log lines."""
import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 390, "height": 844})
    errs = []; p.on("pageerror", lambda e: errs.append(str(e)[:150]))
    for t in sys.argv[1:]:
        p.goto(f"http://127.0.0.1:8770/#t/{t}"); p.wait_for_timeout(2500)
        full = p.evaluate("id => !!((window.DATA.full || {})[id])", int(t))
        log = p.evaluate(r"() => (document.querySelector('#s-log') || {innerText: ''}).innerText.split('\n').slice(0, 6)")
        print(t, full, log)
        p.screenshot(path=f"full{t}.png", full_page=True)
    print("errors", errs); b.close()
