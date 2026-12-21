"""12-19 /impeccable optimize: before/after numbers per surface (signed in): transferred bytes by type, requests,
long tasks (>50 ms) after load, frames per second over 6 s, JS heap. Desktop 1280x720 and phone 390x844.
Uses the real GPU (ANGLE d3d11) so frame rates mean something; prints one line per surface + width."""
import json
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright

TAG = sys.argv[1] if len(sys.argv) > 1 else "before"
PAGES = {
    "relax-app": "https://relax.example.com/",
    "relax-scene": "https://relax.example.com/living.html?scene=ivy-pond",
    "ivy-beta": "https://example.com/home/ivy-beta/app/beta.html?add=hang,lanterns&time=night",
    "home": "https://example.com/home/",
    "jellyfin-livetv": "https://media.example.com/web/#/livetv",
}
OBS = """window.__lt = []; try { new PerformanceObserver(l => l.getEntries().forEach(e => window.__lt.push(e.duration)))
  .observe({ type: 'longtask', buffered: true }); } catch (e) {}"""
FPS = """() => new Promise(ok => { let n = 0; const t0 = performance.now();
  (function f(t) { n++; if (t - t0 < 6000) requestAnimationFrame(f); else ok(+(n / 6).toFixed(1)); })(t0); })"""
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    for vw, vp in (("desk", {"width": 1280, "height": 720}), ("phone", {"width": 390, "height": 844})):
        ctx = b.new_context(viewport=vp, device_scale_factor=1 if vw == "desk" else 3)
        pg = ctx.new_page()
        sign_in(pg)
        if vw == "desk":
            print("gpu:", pg.evaluate("""() => { const g = document.createElement('canvas').getContext('webgl');
              const d = g && g.getExtension('WEBGL_debug_renderer_info'); return d ? g.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'none'; }"""))
        pg.goto("https://media.example.com/", wait_until="networkidle"); pg.wait_for_timeout(3000)
        for name, url in PAGES.items():
            pg.add_init_script(OBS)
            sizes, errs = {}, []
            def on_resp(r, sizes=sizes):
                try:
                    n = int(r.headers.get("content-length") or 0) or len(r.body())
                except Exception:
                    n = 0
                t = r.request.resource_type
                sizes[t] = sizes.get(t, 0) + n
                sizes["_n"] = sizes.get("_n", 0) + 1
            pg.on("response", on_resp)
            pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)[:100]))
            pg.goto("about:blank"); pg.goto(url, wait_until="networkidle"); pg.wait_for_timeout(5000)
            pg.evaluate("window.__lt = []")
            fps = pg.evaluate(FPS)
            lt = pg.evaluate("window.__lt || []")
            heap = pg.evaluate("performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1e6) : null")
            nav = pg.evaluate("""() => { const n = performance.getEntriesByType('navigation')[0];
               const l = performance.getEntriesByType('largest-contentful-paint').pop?.(); return n ? Math.round(n.loadEventEnd) : null; }""")
            pg.remove_listener("response", on_resp)
            kb = {k: round(v / 1024) for k, v in sizes.items() if k != "_n"}
            row = {"reqs": sizes.get("_n", 0), "kb": kb, "total_kb": sum(kb.values()), "fps": fps,
                   "longtasks": len(lt), "lt_max": round(max(lt)) if lt else 0, "heap_mb": heap, "load_ms": nav, "errors": errs[:2]}
            res[f"{name}/{vw}"] = row
            print(f"{name:16} {vw:5} total {row['total_kb']:6} KB reqs {row['reqs']:3} fps {fps:5} longtasks {row['longtasks']} "
                  f"(max {row['lt_max']} ms) heap {heap} MB load {nav} ms  {kb}  {errs[:1]}")
        ctx.close()
    b.close()
json.dump(res, open(f"D:/scratchpad/nuc/session-2026-12-19/optimize/{TAG}.json", "w"), indent=1)
