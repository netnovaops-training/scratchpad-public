import subprocess, time, re, sys
from playwright.sync_api import sync_playwright
tun = subprocess.Popen(["ssh","-N","-L","18788:127.0.0.1:8788","server@100.64.0.10"]); time.sleep(3)
try:
  with sync_playwright() as p:
    b = p.chromium.launch()
    c = b.new_context(viewport={"width":320,"height":700}, extra_http_headers={"X-Auth-Email":"user1@example.com"})
    pg = c.new_page()
    for n in ["home-lean","tickets-children","tickets-lean"]:
        pg.goto(f"http://127.0.0.1:18788/reports/{n}-2026-12-09.html"); pg.wait_for_load_state("networkidle")
        pg.evaluate("document.querySelectorAll('img').forEach(i=>i.loading='eager')"); pg.wait_for_timeout(800)
        r = pg.evaluate("[...document.images].map(i=>i.complete&&i.naturalWidth>0)")
        ov = pg.evaluate("document.documentElement.scrollWidth>innerWidth")
        csp = pg.request.get(pg.url).headers.get("content-security-policy","")
        print(n, "images ok", r, "sideways", ov, "img-src self" , "img-src 'self'" in csp)
        pg.screenshot(path=f"C:/tmp/reports/{n}-320.png", full_page=True)
        pdf = pg.request.get(f"http://127.0.0.1:18788/reports/{n}-2026-12-09.pdf").body()
        print("  pdf images", len(re.findall(rb"/Subtype\s*/Image", pdf)))
    b.close()
finally: tun.terminate()
