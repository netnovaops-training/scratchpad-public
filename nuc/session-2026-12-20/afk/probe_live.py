"""12-20 afk: live perf + network probe for /home and relax (signed in, real GPU). Per page: every response (status,
bytes, type, cache-control, encoding), load timing, then 30 s of CDP metrics (script/layout/task ms per s, JS heap)
and rAF frame times; heap again after 3 min to spot leaks. Writes probe-<name>.json. Usage: probe_live.py [secs]"""
import sys, json, time
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
OUT = "D:/scratchpad/nuc/session-2026-12-20/afk/"
LONG = int(sys.argv[1]) if len(sys.argv) > 1 else 180
PAGES = (("home", "https://example.com/home/"), ("relax", "https://relax.example.com/"))
FRAMES = """() => new Promise(ok => { const t = []; let l = performance.now(); const end = l + 10000;
  (function f(n) { t.push(n - l); l = n; if (n < end) requestAnimationFrame(f); else ok(t); })(l); })"""
def metrics(cdp):
    return {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--enable-precise-memory-info"])
    ctx = b.new_context(viewport={"width": 1600, "height": 900})
    pg = ctx.new_page(); sign_in(pg)
    for name, url in PAGES:
        res, errs, cons = [], [], []
        def on_resp(r):
            try: n = len(r.body()) if r.status < 300 else 0
            except Exception: n = -1
            h = r.headers
            res.append({"u": r.url[:160], "s": r.status, "n": n, "t": h.get("content-type", "")[:30], "cc": h.get("cache-control", ""),
                        "enc": h.get("content-encoding", ""), "from_cache": r.request.timing.get("responseStart", 0) == -1})
        pg.on("response", on_resp); pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("console", lambda m: cons.append(f"{m.type}: {m.text[:160]}") if m.type in ("error", "warning") else None)
        cdp = ctx.new_cdp_session(pg); cdp.send("Performance.enable")
        t0 = time.time(); pg.goto(url, wait_until="load"); tload = time.time() - t0
        nav = pg.evaluate("() => { const n = performance.getEntriesByType('navigation')[0]; return {ttfb: n.responseStart, dcl: n.domContentLoadedEventEnd, load: n.loadEventEnd}; }")
        pg.wait_for_timeout(15000)
        m0 = metrics(cdp); w0 = time.time()
        fr = pg.evaluate(FRAMES)
        m1 = metrics(cdp); dt = time.time() - w0
        rate = {k: round((m1[k] - m0[k]) / dt * 1000, 1) for k in ("ScriptDuration", "LayoutDuration", "RecalcStyleDuration", "TaskDuration")}
        heap1 = round(m1["JSHeapUsedSize"] / 1e6, 1)
        fr.sort(); q = lambda r: round(fr[int(len(fr) * r)], 1)
        pg.wait_for_timeout(LONG * 1000)
        m2 = metrics(cdp)
        out = {"url": url, "load_s": round(tload, 2), "nav": nav, "ms_per_s": rate, "frames": {"n": len(fr), "p50": q(.5), "p95": q(.95), "max": round(fr[-1], 1)},
               "heap_mb": [heap1, round(m2["JSHeapUsedSize"] / 1e6, 1)], "nodes": [m1["Nodes"], m2["Nodes"]], "listeners": [m1["JSEventListeners"], m2["JSEventListeners"]],
               "requests": len(res), "bytes": sum(max(0, r["n"]) for r in res), "res": res, "errors": errs, "console": cons[:40]}
        json.dump(out, open(f"{OUT}probe-{name}.json", "w"), indent=1)
        big = sorted(res, key=lambda r: -r["n"])[:12]
        print(name, {k: out[k] for k in ("load_s", "nav", "ms_per_s", "frames", "heap_mb", "nodes", "requests", "bytes")})
        for r in big: print("   ", r["n"], r["t"], r["enc"] or "-", r["cc"] or "NO-CC", r["u"][-90:])
        print("  errors", errs, "console", cons[:8])
        pg.remove_listener("response", on_resp)
