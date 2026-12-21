"""Step 2 sandbox test: one page per part. Args: SB_DIR [BASE_URL]. Without BASE_URL serves SB_DIR on :8799."""
import subprocess, sys, time, json
from playwright.sync_api import sync_playwright
SB = sys.argv[1]; URL = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8799"
srv = None if len(sys.argv) > 2 else subprocess.Popen([sys.executable, "-m", "http.server", "8799", "-d", SB], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1); res = {}
try:
    with sync_playwright() as p:
        for bname, bt, kw in [("chromium", p.chromium, {"viewport": {"width": 1100, "height": 900}}), ("webkit-iphone", p.webkit, p.devices["iPhone 13"])]:
            b = bt.launch(); pg = b.new_context(**kw).new_page(); errs = []; reqs = []
            pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "cloudflareinsights" not in m.text else None)
            pg.on("request", lambda r: reqs.append(r.url.split("/")[-1]) if r.url.endswith(".json") else None)
            r = {}
            for part, path in [("week", "/capital/"), ("always", "/capital/always/"), ("places", "/capital/places/"), ("support", "/capital/support/"), ("help", "/capital/help/"), ("forms", "/capital/forms/"), ("cal", "/capital/cal/")]:
                reqs.clear(); pg.goto(URL + path); pg.wait_for_timeout(2500)
                cur = pg.evaluate("document.querySelector('[aria-current=page]')?.textContent")
                vis = pg.evaluate("[...document.querySelectorAll('.panel')].filter(e=>e.offsetParent).map(e=>e.id)")
                r[part] = {"current": cur, "visible": vis, "json": sorted(set(reqs)), "hscroll": pg.evaluate("document.documentElement.scrollWidth > innerWidth")}
            pg.goto(URL + "/capital/support/"); pg.wait_for_timeout(2000)
            n0 = pg.evaluate("document.querySelectorAll('#s-day .pill').length")
            pg.click("#s-kind button[data-k=NA]"); pg.click("#s-for button[data-k=women]") if pg.is_visible("#s-for button[data-k=women]") else None; pg.wait_for_timeout(300)
            r["facets"] = {"day_pills_before": n0, "visible_for_pills_after": pg.evaluate("[...document.querySelectorAll('#s-for .pill')].filter(e=>e.offsetParent).map(e=>e.dataset.k)"),
                           "count": pg.text_content("#s-count"), "hash": pg.evaluate("location.hash")}
            pg.goto(URL + "/capital/#support/kind=AA"); pg.wait_for_timeout(2500); r["oldlink"] = pg.evaluate("location.pathname + location.hash")
            pg.goto(URL + "/capital/#eat"); pg.wait_for_timeout(2000); r["oldeat"] = pg.evaluate("location.pathname")
            if bname == "webkit-iphone": pg.goto(URL + "/capital/support/"); pg.wait_for_timeout(2000); pg.screenshot(path="split-iphone-support.png")
            r["errors"] = errs; res[bname] = r; b.close()
finally:
    if srv: srv.terminate()
print(json.dumps(res, indent=1))
