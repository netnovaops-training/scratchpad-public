"""A/B: live relax with vs without cloud pictures (blocked). Main-thread CPU per second and fps, run twice each."""
from playwright.sync_api import sync_playwright
def run(pw, block):
    b = pw.chromium.launch(); pg = b.new_page(viewport={"width":1440,"height":900})
    if block: pg.route("**/living/clouds/**", lambda r: r.abort())
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("https://relax.example.com/", wait_until="load"); pg.wait_for_timeout(3000); pg.click("#start"); pg.wait_for_timeout(12000)
    fr = [f for f in pg.frames if "living.html" in f.url][0]
    fps = fr.evaluate("new Promise(r=>{let n=0,t0=performance.now();const f=()=>{n++; performance.now()-t0<5000?requestAnimationFrame(f):r(n/5)};requestAnimationFrame(f)})")
    cdp = pg.context.new_cdp_session(pg); cdp.send("Performance.enable")
    g = lambda: {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}["TaskDuration"]
    t0 = g(); pg.wait_for_timeout(5000); cpu = (g() - t0) / 5
    b.close(); return round(fps, 1), round(cpu * 1000), len(errs)
with sync_playwright() as pw:
    for i in range(2):
        for block in (False, True):
            print("clouds", "OFF" if block else "ON ", "fps, main-thread ms/s, errors:", run(pw, block))
