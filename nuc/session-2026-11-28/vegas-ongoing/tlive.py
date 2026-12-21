"""tlive.py - test the live Vegas build from ./livetest over http (chromium + webkit iPhone), 2026-11-28.

    python tlive.py            (from the scratchpad vegas folder; serves ./livetest on 127.0.0.1:18778)
"""
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

srv = subprocess.Popen([sys.executable, "-m", "http.server", "18778", "-d", "livetest"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.2)
errs = []
try:
    with sync_playwright() as p:
        for name, bt, dev in (("chromium", p.chromium, None), ("webkit", p.webkit, p.devices["iPhone 13"])):
            b = bt.launch()
            opts = dict(dev) if dev else {"viewport": {"width": 390, "height": 844}}
            ctx = b.new_context(**opts, geolocation={"latitude": 36.1147, "longitude": -115.1728}, permissions=["geolocation"])
            pg = ctx.new_page()
            pg.on("pageerror", lambda e, n=name: errs.append(f"{n}: {e}"))
            pg.on("console", lambda m, n=name: m.type == "error" and errs.append(f"{n} console: {m.text}"))
            pg.goto("http://127.0.0.1:18778/vegas/")
            pg.wait_for_selector("#tickets .ticket", timeout=15000)
            print(name, "range:", pg.inner_text("#range"), "| wx:", pg.locator("#wx div").count(), "| count:", pg.inner_text("#count"))
            print("  fonts:", pg.evaluate("document.fonts.check('20px Bungee') && document.fonts.check('19px \"Atkinson Hyperlegible\"')"))
            pg.click("#near")
            pg.wait_for_timeout(800)
            print("  near:", pg.inner_text("#gpsmsg"), "| first group:", pg.locator("#list h3").first.inner_text())
            pg.click("#mapbox summary")
            pg.wait_for_timeout(1500)
            print("  map pins:", pg.locator(".leaflet-interactive").count())
            print("  eat:", pg.inner_text("#ecount"), "| first place:", pg.locator("#elist .ev .meta").first.inner_text())
            print("  apple:", pg.get_attribute("#apple", "href"))
            print("  tabs:", pg.locator("#tabs").inner_text().replace("\n", " | "))
            print("  scroll:", pg.evaluate("[document.documentElement.scrollWidth, innerWidth]"))
            pg.screenshot(path=f"live-{name}.png")
            b.close()
finally:
    srv.terminate()
print("errors:", errs or "none")
