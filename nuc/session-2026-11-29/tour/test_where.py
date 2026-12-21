"""Step 3 check: town pick -> distances, nearest sort, can-you-make-it chips, remember-on-phone, no location sent."""
import subprocess, sys, time, json
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8799", "-d", "sbx"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
try:
    with sync_playwright() as p:
        for bt, kw in [(p.chromium, {}), (p.webkit, p.devices["iPhone 13"])]:
            b = bt.launch(); ctx = b.new_context(**kw); pg = ctx.new_page(); errs = []; urls = []
            pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("request", lambda r: urls.append(r.url))
            pg.goto("http://127.0.0.1:8799/capital/support/"); pg.wait_for_timeout(2500)
            pg.select_option("#w-town", "Hometown"); pg.wait_for_timeout(500)
            r = {"msg": pg.text_content("#w-msg"), "near": pg.get_attribute("#s-near", "aria-pressed"),
                 "first3": pg.evaluate("[...document.querySelectorAll('#slist .meet .meta')].slice(0,3).map(e=>e.textContent.trim())"),
                 "chips": pg.evaluate("[...document.querySelectorAll('.mk')].slice(0,6).map(e=>e.className+': '+e.textContent)"),
                 "groups3": pg.evaluate("[...document.querySelectorAll('#sgroups .ev b')].slice(0,3).map(e=>e.textContent)"),
                 "stored_before": pg.evaluate("localStorage.getItem('tour-capital-where')")}
            pg.check("#w-keep"); r["stored_after"] = pg.evaluate("localStorage.getItem('tour-capital-where')")
            pg.goto("http://127.0.0.1:8799/capital/places/"); pg.wait_for_timeout(2500)
            r["places_msg"] = pg.text_content("#w-msg"); r["places_first"] = pg.evaluate("document.querySelector('#elist .meta')?.textContent")
            r["leaks"] = [u for u in urls if "Hometown" in u or "42.81" in u]; r["errors"] = errs
            if bt == p.webkit: pg.goto("http://127.0.0.1:8799/capital/support/"); pg.wait_for_timeout(2500); pg.evaluate("document.getElementById('sgroups').scrollIntoView()"); pg.screenshot(path="where-iphone.png")
            print(json.dumps(r, indent=1)); b.close()
finally: srv.terminate()
