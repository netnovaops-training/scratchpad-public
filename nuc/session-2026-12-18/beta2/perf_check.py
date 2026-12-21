"""12-19 plan part 5b performance budget: ivy beta app with and without the hang add-on, desktop + phone size,
signed in, headless (software GL, so numbers are worst-case; compare runs, not absolutes). Per run: fps and p95 frame
time over 8 s after a 5 s settle, long tasks (>50 ms) after load, bytes fetched by the add-on."""
import json, sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
U = "https://example.com/home/ivy-beta/app/beta.html?time=day&wx=clear&xmas=0"
MEASURE = """() => new Promise(res => { const t = []; let last = performance.now(), long = 0;
  new PerformanceObserver(l => long += l.getEntries().length).observe({ type: 'longtask' });
  const end = last + 8000; function f(now) { t.push(now - last); last = now; if (now < end) requestAnimationFrame(f);
    else { t.sort((a, b) => a - b); res({ fps: +(1000 / (t.reduce((a, b) => a + b, 0) / t.length)).toFixed(1),
      p95: +t[Math.floor(t.length * .95)].toFixed(1), long }); } } requestAnimationFrame(f); })"""
out = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for vw, vh, tag in ((1440, 1020, "desktop"), (412, 900, "phone")):
        pg = b.new_page(viewport={"width": vw, "height": vh}); sign_in(pg)
        for add in ("", "hang"):
            got = []; pg.on("response", lambda r: "/addons/" in r.url and got.append(len(r.body() or b"")))
            pg.goto(U + "&add=" + add, wait_until="networkidle"); pg.wait_for_timeout(5000)
            r = pg.evaluate(MEASURE); r["addon_kb"] = sum(got) // 1024; r["addon_files"] = len(got)
            out[f"{tag} {add or 'base'}"] = r; print(tag, add or "base", r, flush=True)
            pg.remove_listener("response", pg._events["response"][0]) if hasattr(pg, "_events") else None
        pg.close()
    b.close()
json.dump(out, open("D:/scratchpad/nuc/session-2026-12-18/beta2/perf.json", "w"), indent=1)
