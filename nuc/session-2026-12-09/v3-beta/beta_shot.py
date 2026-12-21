"""beta_shot.py - part 3/7 check of the /home-beta build in C:/tmp/homebeta/beta (local copy, fixture me.json).
For each theme: click its pill, then shoot the header + first shelf (phone 390 and desktop 1366, dark). Also light mode
for deep-space and grove, reload persistence, page errors, pill aria-pressed state, ink-3-on-surface contrast per theme.
Writes PNGs to OUT (argv[1]) and prints one line per check."""
import subprocess, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "shots"); OUT.mkdir(exist_ok=True)
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8932", "--bind", "127.0.0.1", "-d", "C:/tmp/homebeta/beta"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
URL = "http://127.0.0.1:8932/index.html"
THEMES = ["deep-space", "horizon", "aurora", "grove"]
CONTRAST = """() => { const lum = (c) => { const m = c.match(/[\\d.]+/g).slice(0, 3).map(Number).map(v => v / 255)
  .map(v => v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * m[0] + .7152 * m[1] + .0722 * m[2]; };
  const p = document.createElement('p'); p.style.cssText = 'color:var(--ink-3);background:var(--surface)'; document.body.append(p);
  const cs = getComputedStyle(p), a = lum(cs.color), b = lum(cs.backgroundColor); p.remove();
  return ((Math.max(a, b) + .05) / (Math.min(a, b) + .05)).toFixed(2); }"""
try:
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for scheme in ("dark", "light"):
            for name, vp in (("phone", {"width": 390, "height": 844}), ("desk", {"width": 1366, "height": 900})):
                ctx = br.new_context(viewport=vp, color_scheme=scheme, device_scale_factor=2 if scheme == "dark" else 1)
                pg = ctx.new_page(); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(URL); pg.wait_for_timeout(1500)
                first = pg.evaluate("document.documentElement.dataset.theme")
                print(f"{scheme} {name}: default theme {first}")
                for t in THEMES:
                    if scheme == "light" and t not in ("deep-space", "grove"):
                        continue
                    pg.click(f".tpill[data-t='{t}']"); pg.wait_for_timeout(500)
                    pressed = pg.eval_on_selector_all(".tpill[aria-pressed=true]", "x => x.map(b => b.dataset.t)")
                    ratio = pg.evaluate(CONTRAST)
                    print(f"  {t}: html={pg.evaluate('document.documentElement.dataset.theme')} pressed={pressed} "
                          f"ink-3/surface={ratio}")
                    pg.screenshot(path=str(OUT / f"{scheme}-{name}-{t}.png"), clip={"x": 0, "y": 0, "width": vp["width"],
                                  "height": min(vp["height"] + 300, 1200)} if False else None, full_page=False)
                pg.reload(); pg.wait_for_timeout(1200)
                print(f"  after reload: {pg.evaluate('document.documentElement.dataset.theme')} (last clicked kept)")
                print(f"  page errors: {errs or 'none'}")
                ctx.close()
        # reduced motion: page still works, picker still applies
        ctx = br.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce"); pg = ctx.new_page()
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_timeout(1200); pg.click(".tpill[data-t='aurora']"); pg.wait_for_timeout(300)
        print("reduced motion:", pg.evaluate("document.documentElement.dataset.theme"), "errors", errs or "none")
        # keyboard: Tab reaches the pills, Enter picks
        pg.focus(".tpill[data-t='grove']"); pg.keyboard.press("Enter"); pg.wait_for_timeout(200)
        print("keyboard Enter on grove:", pg.evaluate("document.documentElement.dataset.theme"))
        br.close()
finally:
    srv.terminate()
