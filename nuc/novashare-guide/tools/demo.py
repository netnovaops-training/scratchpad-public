"""demo.py - record the 1-minute Novashare + Abyss demo in the guide-shots sandbox (fake people Jason and Alex).
Each step is its own Playwright video; the start offset of the useful part is noted, ffmpeg trims, captions, joins."""
import json
import pathlib
import re
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

OUT = pathlib.Path(sys.argv[1])
SM = pathlib.Path(sys.argv[2])            # samples from e2e.py
OUT.mkdir(parents=True, exist_ok=True)
PJ, PA = 18393, 18394
AB = "http://share.example"
PIN = "482915"
SIZE = {"width": 390, "height": 844}
PICKER = """window.showDirectoryPicker = async () => {
  const root = await navigator.storage.getDirectory();
  return root.getDirectoryHandle('Novashare', { create: true });
};"""
FORM = """() => { const f = document.createElement('form'); f.method = 'POST'; f.action = '/share';
  f.enctype = 'multipart/form-data'; f.id = 'simshare';
  for (const [n, v] of [['title', ''], ['text', ''], ['url', '']]) { const i = document.createElement('input');
    i.type = 'hidden'; i.name = n; i.value = v; f.append(i); }
  const fi = document.createElement('input'); fi.type = 'file'; fi.name = 'files'; fi.multiple = true; fi.id = 'simfiles';
  f.append(fi); document.body.append(f); }"""
clips = []   # (video path, start offset s, caption)

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome", headless=True, args=[
        "--disable-gpu", "--host-resolver-rules=MAP share.example:80 127.0.0.1:18397",
        "--unsafely-treat-insecure-origin-as-secure=http://share.example"])
    base = dict(viewport=SIZE, is_mobile=True, has_touch=True, color_scheme="dark",
                record_video_dir=str(OUT / "raw"), record_video_size=SIZE)

    def ctx(port=None, **kw):
        c = b.new_context(**({"base_url": f"http://localhost:{port}", "bypass_csp": True} if port else {}), **base, **kw)
        if port:
            c.add_init_script(PICKER)
        return c, c.new_page(), time.monotonic()

    def ready(pg, path):
        pg.goto(path)
        pg.wait_for_selector('body[data-ready="1"]', timeout=60000)

    def finish(c, pg, t0, start, caption):
        v = pg.video
        c.close()
        clips.append((v.path(), max(0.0, start - t0), caption))

    cj, J, tj = ctx(PJ)
    ca, A, ta = ctx(PA)
    for pg, lab in ((J, "My phone"), (A, "Alex's phone")):
        ready(pg, "/devices")
        pg.fill("#label", lab)
        pg.click("#register")
        pg.wait_for_selector('body[data-ready="1"] #this-fp', timeout=60000)
    for pg in (J, A):
        ready(pg, "/devices")
        for _ in range(5):
            ack = pg.locator("[data-ack]")
            if not ack.count():
                break
            ack.first.click()
            pg.wait_for_timeout(1500)
    J.goto("/sending")
    J.evaluate("navigator.serviceWorker.register('/sw.js')")
    J.wait_for_function("!!navigator.serviceWorker.controller", timeout=30000)
    J.goto("/sending")
    J.wait_for_function("!!navigator.serviceWorker.controller", timeout=30000)
    J.evaluate(FORM)
    J.set_input_files("#simfiles", [str(SM / "sample-sheet.pdf")])
    with J.expect_navigation(url=re.compile(r"/relay/share\?k="), timeout=60000):
        J.evaluate("document.getElementById('simshare').submit()")
    J.wait_for_selector('body[data-ready="1"]', timeout=60000)
    s1 = time.monotonic()
    J.wait_for_timeout(2500)
    J.check("#p-alex")
    J.wait_for_timeout(2000)
    J.click("#send")
    J.wait_for_selector("body[data-done=e2e]", timeout=300000)
    J.wait_for_timeout(2500)
    ready(J, "/relay/send")
    J.wait_for_timeout(3000)
    finish(cj, J, tj, s1, "Jason picks Alex and sends")

    ready(A, "/relay/inbox")
    s2 = time.monotonic()
    c = A.locator("#inbox li", has=A.locator(".fname", has_text="sample-sheet.pdf"))
    c.locator(".fname").wait_for(timeout=60000)
    c.scroll_into_view_if_needed()
    A.wait_for_timeout(3000)
    c.locator("[data-act=accept]").click()
    c.locator("[data-saved='1']").wait_for(timeout=120000)
    A.wait_for_timeout(4000)
    finish(ca, A, ta, s2, "Alex accepts: saved")

    cs, S, ts = ctx(extra_http_headers={"X-Auth-Email": "pw@example.test"})
    S.goto(AB + "/new")
    s3 = time.monotonic()
    S.wait_for_timeout(1500)
    S.set_input_files("#file", [str(SM / "sample-plant.png")])
    S.wait_for_timeout(1500)
    S.fill("#to", "Alex")
    S.locator("#pin").scroll_into_view_if_needed()
    S.type("#pin", PIN, delay=150)
    S.wait_for_timeout(1000)
    S.click("#go")
    S.wait_for_selector("#done:not(.hidden)", timeout=60000)
    S.locator("#done").scroll_into_view_if_needed()
    S.wait_for_timeout(3500)
    link = S.input_value("#out")
    finish(cs, S, ts, s3, "One-time link with PIN")

    cv, V, tv = ctx()
    V.goto(link)
    s4 = time.monotonic()
    V.wait_for_selector("#pinBox:not(.hidden)", timeout=20000)
    V.wait_for_timeout(1500)
    V.type("#pin", PIN, delay=150)
    V.click("#unlock")
    V.wait_for_selector("#stage:not(.hidden)", timeout=30000)
    V.wait_for_timeout(2500)
    V.mouse.move(195, 422)
    V.mouse.down()
    V.wait_for_selector("#void", timeout=60000)
    V.mouse.up()
    V.wait_for_timeout(2500)
    finish(cv, V, tv, s4, "Alex: PIN, hold to view")

    cw, W, tw = ctx()
    W.goto(link)
    s5 = time.monotonic()
    W.wait_for_timeout(4500)
    finish(cw, W, tw, s5, "Second open: gone")
    b.close()

(OUT / "clips.json").write_text(json.dumps([(str(p), s, c) for p, s, c in clips]))
print("clips", len(clips))
