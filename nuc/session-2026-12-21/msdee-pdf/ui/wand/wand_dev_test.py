"""WAND-12-21 local check (no server, nothing printed or saved): serves ui/wand/static on 127.0.0.1:8765, plays the
fake panning camera into dev.html, runs the wand until the page is handed off, then checks it with wand_check.
Args: [inline] [throttle=N]  (inline = maths on the page, so CDP CPU throttling applies)."""
import json, os, sys, time, base64
import numpy as np, cv2
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from serve import serve
import wand_check as W

HERE = os.path.dirname(os.path.abspath(__file__))
args = dict(a.split("=") if "=" in a else (a, "1") for a in sys.argv[1:])
serve(os.path.join(HERE, "static"))
cam = os.path.join(HERE, "wandcam.mjpeg") if "card" not in args else os.path.join(os.path.dirname(HERE), "card.mjpeg")
q = "?wanddebug=1" + ("&wandinline=1" if "inline" in args else "")
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                f"--use-file-for-fake-video-capture={cam}"])
    c = b.new_context(viewport={"width": 412, "height": 860}, is_mobile=True, has_touch=True, permissions=["camera"])
    pg = c.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text[:200]))
    if "throttle" in args:
        c.new_cdp_session(pg).send("Emulation.setCPUThrottlingRate", {"rate": float(args["throttle"])})
    if "late" in args:   # test only: the worker's "ready" arrives late (like a slow OpenCV download on the live site)
        pg.add_init_script("""(() => { const W0 = window.Worker; window.Worker = class extends W0 { set onmessage(f) {
          super.onmessage = e => e.data && e.data.t === 'ready' ? setTimeout(() => f(e), %d) : f(e); } }; })()""" % int(float(args["late"]) * 1000))
    pg.goto("http://127.0.0.1:8765/dev.html" + q)
    t0 = time.time(); pg.click("#wandchip")
    if "card" in args:
        pg.wait_for_timeout(300); pg.click("#wand .wcard")
    seen = None
    while time.time() - t0 < 150:
        st = pg.evaluate("""() => { const w = window.__wand; return {out: !!window.__out, coach: document.querySelector('#wand .wcoach').textContent,
            dbg: document.querySelector('#wand .wdbg').textContent, n: Object.keys(w.pieces), err: w.errors} }""")
        key = (st["coach"], tuple(st["n"]))
        if key != seen:
            print(f"{time.time() - t0:5.1f}s", st["coach"], "| caught", st["n"], "|", st["dbg"].replace("\n", " | ")[:260], st["err"][:2])
            seen = key
        if st["out"]:
            break
        if "shot" in args and len(st["n"]) == 1 and not args.get("mid"):
            pg.wait_for_timeout(900); pg.screenshot(path=os.path.join(HERE, "dev", "wand-mid.png")); args["mid"] = 1
        if "early" in args and len(st["n"]) >= 2 and not args.get("clicked"):
            pg.click("#wand .wuse"); args["clicked"] = 1
        pg.wait_for_timeout(250)
    took = round(time.time() - t0, 1)
    if "shot" in args:
        pg.screenshot(path=os.path.join(HERE, "dev", "wand-end.png"))
    out = pg.evaluate("window.__out")
    info = pg.evaluate("""() => { const w = window.__wand, m = a => { const s = [...a].sort((x, y) => x - y); return s[s.length >> 1]; };
        return {page: w.page, med: Object.fromEntries(Object.entries(w.T).map(([k, a]) => [k, a.length ? +m(a).toFixed(1) : null])), n: w.T.total.length,
          pieces: Object.fromEntries(Object.entries(w.pieces).map(([k, p]) => { const c = document.createElement('canvas'); c.width = p.w; c.height = p.h;
            const x = c.getContext('2d'), id = x.createImageData(p.w, p.h), g = new Uint8Array(p.data);
            for (let i = 0; i < g.length; i++) { id.data[i * 4] = id.data[i * 4 + 1] = id.data[i * 4 + 2] = g[i]; id.data[i * 4 + 3] = 255; }
            x.putImageData(id, 0, 0); return [k, c.toDataURL('image/png')]; }))} }""")
    b.close()
print("took", took, "s | frames", info["n"], "| medians ms", info["med"], "| errors", errs)
if not out:
    sys.exit("no page")
if "early" in args:
    img = W.from_url(out["url"]); cv2.imwrite(os.path.join(HERE, "dev", "early_out.png"), img)
    sys.exit(f"early: {out['w']}x{out['h']} quad {out['q']} page {info['page']['exact']} miss {info['page']['miss']}")
if "card" in args:
    img = W.from_url(out["url"]); cv2.imwrite(os.path.join(HERE, "dev", "card_out.png"), img)
    sys.exit(f"card: {out['w']}x{out['h']} quad {out['q']}")
img = W.from_url(out["url"]); cv2.imwrite(os.path.join(HERE, "dev", "stitched.png"), img)
pg_ = info["page"]; print("page", out["w"], "x", out["h"], "exact", pg_["exact"], "miss", pg_["miss"], "stitch ms", round(pg_["ms"]), "pieces", pg_["pieces"])
print("adjust", pg_.get("adjust")); e = W.landmarks(img); print("landmark px err: median", float(np.median(e)), "max", max(e), e)
if pg_["exact"]:
    print("seams (ghost ratio, light steps, mean diff):", W.seams(img, pg_["foot"]))
print("sharp (stop, ratio vs sharp frame):", W.sharp({k: W.from_url(v) for k, v in info["pieces"].items()}))
if "truth" in args or True:
    for line in W.truth({k: W.from_url(v) for k, v in info["pieces"].items()}, pg_):
        print(line)
