"""12-20 afk2 evidence: relax index (signed out, public) on desktop + phone: console, failed requests, request count,
bytes, and a screenshot after load and after a tap. Usage: tour.py"""
import sys, json
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk2/"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    for name, kw in (("desktop", {"viewport": {"width": 1600, "height": 900}}), ("phone", p.devices["Pixel 7"])):
        ctx = b.new_context(**kw); pg = ctx.new_page(); log = []; req = []
        pg.on("console", lambda m: log.append((m.type, m.text[:160])) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: log.append(("pageerror", str(e)[:160])))
        pg.on("requestfailed", lambda r: log.append(("failed", r.url[:100], r.failure)))
        pg.on("response", lambda r: req.append((r.status, r.url.split("?")[0][-60:], int(r.headers.get("content-length") or 0))))
        pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(9000)
        pg.screenshot(path=f"{OUT}tour-{name}-load.png")
        print(name, "requests", len(req), "bytes~", sum(x[2] for x in req), "status>=400", [x for x in req if x[0] >= 400][:8])
        print(name, "log", log[:12])
        print(name, "buttons", pg.evaluate("() => [...document.querySelectorAll('button,a,[role=button],select,input')].filter(e => e.offsetParent).map(e => (e.getAttribute('aria-label') || e.textContent || e.title || e.name || '').trim().slice(0, 30)).slice(0, 60)"))
        ctx.close()
