"""Optimize check 12-21: open Mom's Find viewer on a 118-page paper (phone size) and count big-page requests.
Signs in like ticket_shot.py (CRAWL_EMAIL/CRAWL_PASSWORD via pass-cli run, never printed)."""
import sys, time
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 412, "height": 823}, is_mobile=True, has_touch=True)
    pg = ctx.new_page(); big = []
    pg.on("request", lambda r: "/big" in r.url and big.append(r.url.rsplit("/", 1)[-1]))
    assert sign_in(pg), "sign-in failed"
    pg.goto("https://msdee.example.com/find", wait_until="networkidle")
    t = time.time(); pg.fill("#findq", "physical activity"); pg.wait_for_selector(".hit", timeout=15000)
    print("first results ms", int((time.time() - t) * 1000))
    pg.click(".hit[data-id='1']"); pg.wait_for_timeout(6000)
    print("big pages requested on open:", len(big), big[:8])
    cls = pg.evaluate("""new Promise(r=>{let v=0;new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput)v+=e.value}).observe({type:'layout-shift',buffered:true});setTimeout(()=>r(v),500)})""")
    print("CLS", round(cls, 3)); b.close()
