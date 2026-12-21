"""t4b.py - browser check of the /todo/t/<ID> case view (part 4b), Chromium + WebKit, phone 390 and desktop 1280.
Serves the live page, script and JSON (pulled from the NUC with curl beforehand into ./h) from a local http.server,
so no sign-in is needed. Checks: no JS errors, no sideways scroll, 6 tabs, arrow keys move between tabs, hash opens
a tab, ticket text set as text (a '<' in data shows as text). Writes shot-<engine>-<width>.png."""
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

srv = subprocess.Popen([sys.executable, "-m", "http.server", "8798", "--bind", "127.0.0.1", "-d", "h"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
fails = 0
try:
    with sync_playwright() as p:
        for eng in ("chromium", "webkit"):
            b = getattr(p, eng).launch()
            for w, hgt in ((390, 844), (1280, 900)):
                pg = b.new_page(viewport={"width": w, "height": hgt})
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto("http://127.0.0.1:8798/todo/t/1099/#steps")
                pg.wait_for_selector("[role=tab]")
                r = pg.evaluate("""()=>({sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth,
                  tabs:document.querySelectorAll('[role=tab]').length,
                  sel:document.querySelector('[role=tab][aria-selected=true]').textContent,
                  steps:document.querySelectorAll('ol.steps li').length,
                  title:document.getElementById('title').textContent.slice(0,40),
                  scripts:document.querySelectorAll('main script').length})""")
                pg.focus("[role=tab][aria-selected=true]")
                pg.keyboard.press("ArrowRight")
                after = pg.evaluate("document.querySelector('[role=tab][aria-selected=true]').textContent")
                pg.screenshot(path=f"shot-{eng}-{w}.png", full_page=True)
                ok = (not errs and r["sw"] <= r["cw"] and r["tabs"] == 6 and r["sel"] == "Steps"
                      and r["steps"] > 0 and after == "Notes" and r["scripts"] == 0)
                fails += not ok
                print("PASS" if ok else "FAIL", eng, w, r, "arrow->", after, "errors:", errs)
                pg.close()
            b.close()
finally:
    srv.terminate()
print("ALL PASS" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
