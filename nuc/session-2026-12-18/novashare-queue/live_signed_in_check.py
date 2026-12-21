"""Signed-in check of live Novashare after the 12-18 Background Sync build (novashare-rebuild step 7).
Signs in with ticket_shot.sign_in (CRAWL_EMAIL / CRAWL_PASSWORD injected by pass-cli run, never printed), opens
the start page and /sending, and reports: console errors (CSP / Trusted Types), whether the service worker becomes
active (= /atomic.js imported under Trusted Types), and whether Background Sync can register.
Run: pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- \
       C:/Users/USER/.venvs/cardart/Scripts/python.exe live_signed_in_check.py
"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in

errs = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    ctx = b.new_context(viewport={"width": 412, "height": 823}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror " + str(e)[:160]))
    print("signed in:", sign_in(pg))
    for path in ("", "sending"):
        r = pg.goto("https://drop.example.com/" + path, wait_until="load")
        pg.wait_for_timeout(3000)
        print(path or "/", r.status if r else None, "|", pg.evaluate("() => location.pathname"))
    sw = pg.evaluate("() => Promise.race([navigator.serviceWorker.ready.then(r => !!r.active), new Promise(r => setTimeout(() => r(false), 10000))])")
    print("service worker active:", sw)
    print("sync can register:", pg.evaluate("() => navigator.serviceWorker.ready.then(r => r.sync ? r.sync.register('ns-send-check').then(() => 'yes', e => 'no: ' + e.message) : 'no API')"))
    print("console errors:", errs or "none")
    b.close()
