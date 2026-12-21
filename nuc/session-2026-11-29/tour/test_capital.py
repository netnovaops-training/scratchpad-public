"""Playwright check of the redesigned Capital page in a local sandbox (python -m http.server on sbx/)."""
import subprocess, sys, time, json
from playwright.sync_api import sync_playwright
SB = sys.argv[1]; OUT = sys.argv[2]
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8799", "-d", SB], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1); res = {}
try:
    with sync_playwright() as p:
        for name, kw in [("desk", dict(viewport={"width": 1100, "height": 900})), ("phone", dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True))]:
            b = p.chromium.launch(); ctx = b.new_context(**kw); pg = ctx.new_page(); errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None); pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("http://127.0.0.1:8799/capital/"); pg.wait_for_timeout(2500)
            pg.screenshot(path=f"{OUT}/cap-{name}-top.png")
            # keyboard: focus selected tab, ArrowRight x3 -> Support
            pg.focus("#t-week"); [pg.keyboard.press("ArrowRight") for _ in range(3)]; pg.wait_for_timeout(1500)
            r = {"errors": errs[:], "hash": pg.evaluate("location.hash"), "sel": pg.evaluate("document.activeElement.id"),
                 "panelVisible": pg.is_visible("#p-support"), "weekHidden": pg.is_hidden("#p-week"), "load": pg.text_content("#s-load"),
                 "count": pg.text_content("#s-count"), "hscroll": pg.evaluate("document.documentElement.scrollWidth > innerWidth")}
            pg.click("#s-kind button[data-k=NA]"); pg.click("#s-day button[data-k=today]"); pg.wait_for_timeout(300)
            r["na_today"] = pg.text_content("#s-count"); r["hash2"] = pg.evaluate("location.hash")
            pg.click("#s-clear"); pg.click("#slist .save >> nth=0"); pg.click("#s-for button[data-k=saved]"); pg.wait_for_timeout(200)
            r["saved"] = pg.text_content("#s-count"); r["ls"] = pg.evaluate("localStorage.getItem('tour-capital-saved')")
            pg.screenshot(path=f"{OUT}/cap-{name}-support.png", full_page=False)
            pg.click("#s-clear"); pg.evaluate("document.getElementById('s-now').scrollIntoView()"); pg.screenshot(path=f"{OUT}/cap-{name}-help.png")
            pg.goto("http://127.0.0.1:8799/capital/#eat"); pg.wait_for_timeout(1500); r["eatHash"] = pg.is_visible("#p-places")
            r["errors"] = errs; res[name] = r; b.close()
        b = p.chromium.launch(); ctx = b.new_context(reduced_motion="reduce"); pg = ctx.new_page(); pg.goto("http://127.0.0.1:8799/capital/"); pg.wait_for_timeout(1500)
        pg.screenshot(path=f"{OUT}/cap-reduced.png", clip={"x": 0, "y": 0, "width": 1280, "height": 700}); b.close()
finally:
    srv.terminate()
print(json.dumps(res, indent=1))
