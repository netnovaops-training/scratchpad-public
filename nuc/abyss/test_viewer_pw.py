#!/usr/bin/env python3
"""test_viewer_pw.py - Abyss step 3b browser check (Playwright + real Chrome), 2026-11-24.

Runs on the PC (Playwright + Chrome are there; the NUC sandbox has no browser) against the SANDBOX container
through an SSH tunnel, never against the live one:

    # NUC: sandbox container on 127.0.0.1:8301 with ABYSS_ADMIN_EMAILS=pw@example.test (see README "Test")
    ssh -N -L 18301:127.0.0.1:8301 server@100.64.0.10
    python test_viewer_pw.py http://127.0.0.1:18301

Items are made in the page like send.js does (canvas PNGs, AES-GCM per part, AAD "abyss:<i>/<n>"), as the test
admin. Screenshots are measured with Pillow: "dark" = all channels < 40; "mark" = watermark pixels (near-white or
the orange headline); "colour" = near one of the test image colours. Prints PASS/FAIL; exit 1 if any fail.
"""
import io
import json
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18301").rstrip("/")
ADMIN = "pw@example.test"
COLOURS = [(230, 40, 40), (40, 200, 60), (40, 90, 230)]
ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + extra + "]") if extra else ""), flush=True)


MAKE_JS = """async ([admin, colours, hold]) => {
  const b64u = b => { let s = ""; for (const x of new Uint8Array(b)) s += String.fromCharCode(x);
    return btoa(s).replace(/\\+/g, "-").replace(/\\//g, "_").replace(/=+$/, ""); };
  const key = crypto.getRandomValues(new Uint8Array(32));
  const ck = await crypto.subtle.importKey("raw", key, "AES-GCM", false, ["encrypt"]);
  const body = [], parts = [], n = colours.length;
  for (let i = 0; i < n; i++) {
    const c = new OffscreenCanvas(800, 600), x = c.getContext("2d");
    x.fillStyle = "rgb(" + colours[i].join(",") + ")"; x.fillRect(0, 0, 800, 600);
    const png = new Uint8Array(await (await c.convertToBlob({type: "image/png"})).arrayBuffer());
    const mime = new TextEncoder().encode("image/png"), head = new Uint8Array(2);
    new DataView(head.buffer).setUint16(0, mime.length);
    const plain = new Uint8Array(2 + mime.length + png.length); plain.set(head); plain.set(mime, 2); plain.set(png, 2 + mime.length);
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ct = await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: new TextEncoder().encode("abyss:" + i + "/" + n)}, ck, plain);
    body.push(iv, ct); parts.push({type: "image", size: 12 + ct.byteLength});
  }
  const meta = {type: "image", expiry_hours: 1, view_seconds: 60, recipient: "PW Tester", pin_wrapped: false,
                secure_only: false, hold, parts};
  const r = await fetch("/api/items", {method: "POST", body: new Blob(body),
    headers: {"X-Auth-Email": admin, "X-Abyss-Meta": JSON.stringify(meta), "Content-Type": "application/octet-stream"}});
  const j = await r.json();
  return {status: r.status, id: j.id, frag: b64u(key)};
}"""


def stats(png, colour=None):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    im = im.resize((im.width // 4, im.height // 4))
    px = list(im.get_flattened_data())
    n = len(px)
    dark = sum(1 for r, g, b in px if r < 40 and g < 40 and b < 40) / n
    mark = sum(1 for r, g, b in px if (r > 170 and g > 170 and b > 170) or (r > 200 and 90 < g < 170 and b < 100)) / n
    col = 0.0
    if colour:
        col = sum(1 for p in px if all(abs(a - b) < 60 for a, b in zip(p, colour))) / n
    return {"dark": round(dark, 3), "mark": round(mark, 4), "colour": round(col, 3)}


def noise_frac(png, colour):
    """Share of centre pixels that differ from the solid test colour by > 12 in a channel (flicker noise)."""
    im = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = im.size
    box = im.crop((w // 2 - 60, h // 2 - 60, w // 2 + 60, h // 2 + 60))
    px = list(box.get_flattened_data())
    return sum(1 for p in px if max(abs(a - b) for a, b in zip(p, colour)) > 12) / len(px)


def note_for(page, oid):
    rows = page.evaluate("""async a => (await (await fetch("/api/items", {headers: {"X-Auth-Email": a}})).json()).items""", ADMIN)
    return next((r for r in rows if r["id"] == oid[:6]), None)


def make(page, colours, hold=True):
    page.goto(BASE + "/healthz")
    r = page.evaluate(MAKE_JS, [ADMIN, [list(c) for c in colours], hold])
    assert r["status"] == 200, r
    return r


def open_view(page, item):
    page.goto(BASE + "/v/" + item["id"] + "#k=" + item["frag"])
    page.click("#open")
    page.wait_for_selector("#stage:not(.hidden)", timeout=15000)
    time.sleep(1.8)                                  # past the 1.5 s resize grace


def hold(page, secs=0.5):
    vp = page.viewport_size
    page.mouse.move(vp["width"] / 2, vp["height"] / 2)
    page.mouse.down()
    time.sleep(secs)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1000, "height": 760})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    # 1. one photo, hold-to-view: black+watermark, hold shows pixels (with flicker noise), release black, blur burns
    item = make(page, [COLOURS[0]])
    open_view(page, item)
    s = stats(page.screenshot(), COLOURS[0])
    check("not held: mostly black with watermark pixels, no photo", s["dark"] > 0.55 and s["mark"] > 0.004 and s["colour"] < 0.05, json.dumps(s))
    hold(page)
    shot = page.screenshot()
    s = stats(shot, COLOURS[0])
    check("held: the photo's pixels show", s["colour"] > 0.30, json.dumps(s))
    nf = noise_frac(shot, COLOURS[0])
    fps = page.evaluate("() => new Promise(r => { let n = 0; const t0 = performance.now(); const f = t => { if (++n < 61) requestAnimationFrame(f); else r(60000 / (t - t0)); }; requestAnimationFrame(f); })")
    check("flicker: one screenshot is a noisy frame (or plain if rAF < 50 fps)", nf > 0.3 or fps < 50,
          "noisy share %.2f, rAF %.0f fps" % (nf, fps))
    page.mouse.up()
    time.sleep(0.3)
    s = stats(page.screenshot(), COLOURS[0])
    check("released: black with watermark again", s["dark"] > 0.55 and s["mark"] > 0.004 and s["colour"] < 0.05, json.dumps(s))
    hold(page, 0.3)
    page.evaluate("() => window.dispatchEvent(new Event('blur'))")
    time.sleep(0.4)
    s = stats(page.screenshot(), COLOURS[0])
    page.mouse.up()
    check("after blur (while held): mostly black + watermark, no photo", s["dark"] > 0.55 and s["mark"] > 0.004 and s["colour"] < 0.02, json.dumps(s))
    time.sleep(0.5)
    n = note_for(page, item["id"])
    check("blur burned it; Jason's note has the reason", n and n["state"] == "burned" and n["burn_reasons"][:1] == ["blur"]
          and n["burned_during_view"], json.dumps(n))

    # 2. album of 3: next button and arrow key page through; each part held shows its own colour; blur burns all
    item = make(page, COLOURS)
    open_view(page, item)
    check("album counter 1 / 3", page.text_content("#count") == "1 / 3")
    seen = []
    for i in range(3):
        hold(page, 0.4)
        seen.append(stats(page.screenshot(), COLOURS[i])["colour"])
        page.mouse.up()
        time.sleep(0.2)
        if i == 0:
            page.click("#next")
        elif i == 1:
            page.keyboard.press("ArrowRight")
        time.sleep(0.4)
    check("next button and ArrowRight show parts 2 and 3", page.text_content("#count") == "3 / 3" and all(x > 0.3 for x in seen),
          "colour shares %s" % seen)
    page.keyboard.press("ArrowLeft")
    time.sleep(0.4)
    check("ArrowLeft goes back to 2 / 3", page.text_content("#count") == "2 / 3")
    page.evaluate("() => window.dispatchEvent(new Event('blur'))")
    time.sleep(0.5)
    s = stats(page.screenshot(), COLOURS[1])
    n = note_for(page, item["id"])
    check("album blur: black + watermark, nav hidden, whole album burned", s["dark"] > 0.55 and s["mark"] > 0.004
          and page.is_hidden("#next") and n and n["state"] == "burned" and n["parts"] == 3, json.dumps([s, n]))
    st = page.evaluate("async id => (await fetch('/api/items/' + id + '/open', {method: 'POST'})).status", item["id"])
    check("album open after burn -> 410", st == 410)

    # 3. a drag on the media burns
    item = make(page, [COLOURS[2]])
    open_view(page, item)
    hold(page, 0.6)
    vp = page.viewport_size
    page.mouse.move(vp["width"] / 2, vp["height"] / 2 + 120, steps=8)
    time.sleep(0.4)
    s = stats(page.screenshot(), COLOURS[2])
    page.mouse.up()
    time.sleep(0.4)
    n = note_for(page, item["id"])
    check("drag: black + watermark, burned with reason drag", s["colour"] < 0.02 and s["mark"] > 0.004 and n
          and n["burn_reasons"][:1] == ["drag"], json.dumps([s, n]))

    # 4. hold off: visible without holding
    item = make(page, [COLOURS[1]], hold=False)
    open_view(page, item)
    s = stats(page.screenshot(), COLOURS[1])
    check("hold off: photo shows without a hold", s["colour"] > 0.30, json.dumps(s))
    page.click("#close")
    time.sleep(0.3)
    n = note_for(page, item["id"])
    check("Done ends it without a burn (note: opened, no reason)", n and n["state"] == "opened" and not n["burn_reasons"], json.dumps(n))

    # 5. the real send page: pick 3 photos (multiple), thumbnails, remove one, send, open the album link
    import tempfile, os
    tmp = tempfile.mkdtemp(prefix="abyss-pw-")
    paths = []
    for i, c in enumerate(COLOURS):
        f = os.path.join(tmp, "p%d.png" % i)
        Image.new("RGB", (640, 480), c).save(f)
        paths.append(f)
    sctx = browser.new_context(viewport={"width": 1000, "height": 760}, extra_http_headers={"X-Auth-Email": ADMIN})
    sp = sctx.new_page()
    sp.on("pageerror", lambda e: errors.append(str(e)))
    sp.goto(BASE + "/new")
    sp.set_input_files("#file", paths)
    n3 = sp.locator("#thumbs .thumb").count()
    srcs = sp.eval_on_selector_all("#thumbs img", "els => els.map(e => e.src.slice(0, 5))")
    sp.click("#thumbs .thumb:nth-child(2) button")
    check("send page: 3 picked -> 3 local blob: thumbnails; remove -> 2", n3 == 3 and srcs == ["blob:"] * 3
          and sp.locator("#thumbs .thumb").count() == 2, "%d %s" % (n3, srcs))
    sp.fill("#to", "PW Album")
    sp.click("#go")
    sp.wait_for_selector("#done:not(.hidden)", timeout=20000)
    link = sp.input_value("#out")
    time.sleep(0.5)
    notes = sp.text_content("#notesList")
    check("send page: link made; notes list it as an album of 2", "/v/" in link and "#k=" in link and "album of 2" in notes)
    page.goto(link)
    page.click("#open")
    page.wait_for_selector("#stage:not(.hidden)", timeout=15000)
    time.sleep(1.8)
    hold(page, 0.4)
    s1 = stats(page.screenshot(), COLOURS[0])["colour"]
    page.mouse.up()
    page.click("#next")
    time.sleep(0.4)
    hold(page, 0.4)
    s2 = stats(page.screenshot(), COLOURS[2])["colour"]
    page.mouse.up()
    check("album from the send page: 1 / 2 is photo 1, 2 / 2 is photo 3 (the removed one is gone)",
          page.text_content("#count") == "2 / 2" and s1 > 0.3 and s2 > 0.3, "%.2f %.2f" % (s1, s2))
    sctx.close()

    check("no page errors", not errors, "; ".join(errors[:3]))
    browser.close()

print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
