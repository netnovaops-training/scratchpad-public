# 12-18 living-layers check: ivy-pond with library sprites (far trees, right-bank shrub, cattails, path pebbles) and
# their live reflections; day / evening rain / storm wind / reduced motion; console errors, frame pacing, long tasks.
from playwright.sync_api import sync_playwright
U = "http://127.0.0.1:8598/living.html?scene=ivy-pond&season=summer"
PERF = """() => new Promise(ok => { const t = []; let n = 0, lt = 0;
  try { new PerformanceObserver(l => { lt += l.getEntries().length; }).observe({ type: "longtask", buffered: false }); } catch (e) {}
  (function f(now) { t.push(now); if (++n < 180) requestAnimationFrame(f); else {
    const d = t.slice(1).map((v, i) => v - t[i]).sort((a, b) => a - b);
    ok({ medianMs: +d[d.length >> 1].toFixed(1), p95Ms: +d[Math.floor(d.length * .95)].toFixed(1), longTasks: lt,
         lyr: !!document.querySelector('canvas.lyr'), placed: (window.Living && Living.ctx && document.querySelector('canvas.lyr')) ? 'yes' : 'no' }); } })(performance.now()); })"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for tag, q, rm in (("day", "&time=day&wx=clear", "no-preference"), ("evening-rain", "&time=evening&wx=rain", "no-preference"),
                       ("storm", "&time=day&wx=storm", "no-preference"), ("still", "&time=day&wx=clear", "reduce")):
        c = b.new_context(viewport={"width": 1280, "height": 900}, reduced_motion=rm); pg = c.new_page()
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:120])); pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:120]))
        pg.goto(U + q); pg.wait_for_timeout(7000)
        perf = pg.evaluate(PERF) if rm != "reduce" else {}
        pg.screenshot(path=f"layers-{tag}.png")
        print(tag, perf, "errors:", errs[:3]); c.close()
    b.close()
