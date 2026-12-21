import sys, concurrent.futures as cf, urllib.request, ssl
from playwright.sync_api import sync_playwright
PAGES = ["https://tour.example.com/vegas/", "https://help.example.com/tucson/", "https://example.com/help/phoenix/", "https://example.com/help/las-vegas/"]
def status(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, method="GET", headers={"User-Agent": "Mozilla/5.0 (link check)"}), timeout=15)
        return r.status
    except urllib.error.HTTPError as e: return e.code
    except Exception as e: return type(e).__name__
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 390, "height": 844})
    for pg in PAGES:
        p.goto(pg, wait_until="load"); p.wait_for_timeout(2500)
        links = sorted({h for h in p.eval_on_selector_all("a[href]", "as=>as.map(a=>a.href)") if h.startswith("http")})
        with cf.ThreadPoolExecutor(12) as ex: res = list(ex.map(status, links))
        bad = [(s, u) for s, u in zip(res, links) if s in (404, 410) or (isinstance(s, str) and s != "TimeoutError")]
        print(pg, "links", len(links), "bad", len(bad), "sideways", p.evaluate("document.documentElement.scrollWidth>innerWidth"))
        for s, u in bad: print("   ", s, u[:110])
    b.close()
