"""WAND-12-21 live check on https://msdee.example.com with a fake panning camera (make_wandcam.py).
As Jason (temp device link, switched off in finally): Wand scan -> 6 boxes green -> page into the normal scanner
(flatten, rescan check) -> landmarks / seams / blur checks -> Use this page -> Done, read it -> review sheet fills.
NOTHING is saved or printed: the review sheet is closed with "Start over".
Then the speed run: same scan with the maths on the page (?wandinline=1) under CDP CPU throttle x4.
Run: python wand_test.py   (PYTHONIOENCODING=utf-8)"""
import os, subprocess, sys, time
import numpy as np, cv2
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wand_check as W

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = "https://msdee.example.com/"
N = "Wand test (temp)"
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
cam = os.path.join(HERE, "wandcam.mjpeg")
MED = """() => { const w = window.__wand, m = a => { const s = [...a].sort((x, y) => x - y); return s.length ? +s[s.length >> 1].toFixed(1) : null; };
  return {n: w.T.total.length, med: Object.fromEntries(Object.entries(w.T).map(([k, a]) => [k, m(a)])), page: w.page, errors: w.errors} }"""
PIECES = """() => Object.fromEntries(Object.entries(window.__wand.pieces).map(([k, p]) => { const c = document.createElement('canvas'); c.width = p.w; c.height = p.h;
  const x = c.getContext('2d'), id = x.createImageData(p.w, p.h), g = new Uint8Array(p.data);
  for (let i = 0; i < g.length; i++) { id.data[i * 4] = id.data[i * 4 + 1] = id.data[i * 4 + 2] = g[i]; id.data[i * 4 + 3] = 255; }
  x.putImageData(id, 0, 0); return [k, c.toDataURL('image/png')]; }))"""


def run_wand(pg, t_max, log):
    t0 = time.time(); pg.locator("#wandchip").click(); seen = None
    while time.time() - t0 < t_max:
        st = pg.evaluate("() => ({done: !!document.querySelector('#scan2') && document.querySelector('#scan2').open && !document.querySelector('#scan2 .s2done').hidden,"
                         " coach: document.querySelector('#wand .wcoach').textContent, count: document.querySelector('#wand .wcount').textContent})")
        if (st["coach"], st["count"]) != seen:
            seen = (st["coach"], st["count"]); log.append(f"{time.time() - t0:5.1f}s {st['count']}: {st['coach']}")
        if st["done"]:
            return round(time.time() - t0, 1)
        pg.wait_for_timeout(250)
    return None


results = {}
try:
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                    f"--use-file-for-fake-video-capture={cam}"])
        link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' jason"); assert "/d/" in link, "no device link"
        c = b.new_context(viewport={"width": 412, "height": 860}, is_mobile=True, has_touch=True, permissions=["camera"])
        pg = c.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("dialog", lambda d: d.accept())   # only "Start over" asks; nothing is saved
        pg.goto(link); pg.goto(SITE + "?wanddebug=1", wait_until="load")
        results["files"] = pg.evaluate("Promise.all(['/wand.js?v=wd1223','/wandgrid.js?v=wd1221','/wandworker.js?v=wd1223'].map(u => fetch(u).then(r => r.status)))")
        log = []; took = run_wand(pg, 150, log)
        print("\n".join(log)); results["took_s"] = took
        assert took, "the wand did not finish"
        pg.wait_for_timeout(600); pg.screenshot(path=os.path.join(HERE, "dev", "live-wand-result.png"))
        info = pg.evaluate(MED); pieces = pg.evaluate(PIECES)
        res = W.from_url(pg.evaluate("document.querySelector('#scan2 .s2res').toDataURL('image/png')"))
        cv2.imwrite(os.path.join(HERE, "dev", "live-flat.png"), res)
        results["msg"] = pg.locator("#scan2 .s2msg").inner_text(); results["bad"] = pg.evaluate("document.querySelector('#scan2').dataset.bad")
        results["size"] = list(res.shape[::-1]); results["frames"] = info["n"]; results["med_ms"] = info["med"]
        results["exact"] = info["page"]["exact"]; results["stitch_ms"] = round(info["page"]["ms"]); results["adjust"] = info["page"].get("adjust")
        e = W.landmarks(res); results["landmarks"] = {"median": float(np.median(e)), "max": max(e)}
        results["seams"] = W.seams(res, info["page"]["foot"])
        pg_imgs = {k: W.from_url(v) for k, v in pieces.items()}
        for k, im in pg_imgs.items(): cv2.imwrite(os.path.join(HERE, "dev", f"live-piece{k}.png"), im)
        results["sharp"] = W.sharp(pg_imgs)
        results["caught"] = sorted(pieces)
        # into the normal flow: Use this page -> Done, read it -> review sheet (no save)
        pg.locator("#scan2 .s2use").click(); pg.locator("#scan2 .s2b").wait_for(state="visible", timeout=60000)
        pg.locator("#scan2 .s2read").click(); pg.locator("#review").wait_for(state="visible"); t1 = time.time()
        pg.wait_for_function("!document.querySelector('#review .rvsave').disabled", timeout=300000)
        results["read_s"] = round(time.time() - t1); pg.wait_for_timeout(1200)
        pg.screenshot(path=os.path.join(HERE, "dev", "live-wand-review.png"))
        results["title"] = pg.locator("#review [name=title]").input_value()
        results["ocr_chars"] = len(pg.locator("#review .rvwords pre").text_content() or "")
        pg.locator("#review .rvquit").click(); pg.wait_for_timeout(500)
        results["review_closed"] = pg.evaluate("!document.querySelector('#review').open")
        results["errors"] = errs + info["errors"]
        pg.close()
        # speed run (same sign-in): maths on the page, CPU x4 slower (Chrome's throttle does not reach Web Workers)
        pg = c.new_page(); errs2 = []; pg.on("pageerror", lambda e: errs2.append(str(e)[:200]))
        pg.goto(SITE + "?wanddebug=1&wandinline=1", wait_until="load")
        c.new_cdp_session(pg).send("Emulation.setCPUThrottlingRate", {"rate": 4})
        log = []; took = run_wand(pg, 240, log)
        print("\n".join(log[-4:]))
        info = pg.evaluate(MED)
        results["throttled"] = {"took_s": took, "frames": info["n"], "med_ms": info["med"], "errors": errs2 + info["errors"]}
        if took:
            res = W.from_url(pg.evaluate("document.querySelector('#scan2 .s2res').toDataURL('image/png')"))
            e = W.landmarks(res); results["throttled"]["landmarks"] = {"median": float(np.median(e)), "max": max(e)}
        c.close(); b.close()
finally:
    for k, v in results.items():
        print(f"{k}: {v}")
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
