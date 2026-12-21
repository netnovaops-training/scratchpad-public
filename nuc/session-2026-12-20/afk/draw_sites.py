"""12-20 afk: time every 2D drawImage / fill / texImage2D call by the source line that made it (init script wraps the
prototypes; Error().stack gives the caller). 8 s window after 15 s settle. Usage: draw_sites.py <url> <label>"""
import sys
sys.path.insert(0, "D:/scratchpad/tools")
from ticket_shot import sign_in
from playwright.sync_api import sync_playwright
url, label = sys.argv[1], sys.argv[2]
INIT = """(() => { const S = window.__sites = {}; let on = false; window.__siteOn = v => { on = v; };
  const wrap = (P, n) => { const o = P[n]; P[n] = function (...a) { if (!on) return o.apply(this, a);
    const t0 = performance.now(); try { return o.apply(this, a); } finally { const d = performance.now() - t0;
      const l = (new Error().stack.split("\\n")[2] || "").trim().replace(/^at /, "").replace(/\\?v=\\w+/, "").replace(/https?:\\/\\/[^/]+/, "");
      const k = n + " " + l + (n === "drawImage" && this.canvas ? " " + this.canvas.width + "x" + this.canvas.height : ""); const e = S[k] || (S[k] = [0, 0]); e[0] += d; e[1]++; } }; };
  for (const n of ["drawImage", "fillRect", "fill", "putImageData", "getImageData"]) wrap(CanvasRenderingContext2D.prototype, n);
  for (const n of ["texImage2D", "texSubImage2D", "drawArrays"]) { wrap(WebGLRenderingContext.prototype, n); wrap(WebGL2RenderingContext.prototype, n); } })();"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    ctx = b.new_context(viewport={"width": 1600, "height": 900}); ctx.add_init_script(INIT); pg = ctx.new_page(); sign_in(pg)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(15000)
    pg.evaluate("() => window.__siteOn(true)"); pg.wait_for_timeout(8000); pg.evaluate("() => window.__siteOn(false)")
    s = pg.evaluate("() => Object.entries(window.__sites).sort((a, b) => b[1][0] - a[1][0]).slice(0, 30)")
    tot = sum(v[0] for _, v in s)
    print(label, "top sites, ms per second (calls per second):")
    for k, (ms, n) in s: print(f"{ms/8:7.2f} ms/s {n/8:7.0f}/s  {k[-120:]}")
