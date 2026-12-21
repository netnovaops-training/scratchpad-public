#!/usr/bin/env python3
"""test_viewer_pw.py - Abyss viewer browser check (Playwright + real Chrome), 2026-11-24 batch (hold to play).

Runs on the PC against the SANDBOX only (compose project abyssrb-sb on the NUC), through the sandbox Caddy, which
adds the proxy secret the app now needs before it trusts X-Auth-Email:

    ssh -N -L 18312:127.0.0.1:8312 server@100.64.0.10
    python test_viewer_pw.py http://127.0.0.1:18312

2026-11-24: run it on a FRESH sandbox (sandbox/shares-sb.sh down, then up; port 18347, tunnel -L 18347:127.0.0.1:18347).
That compose sets ABYSS_PER_HOUR=500, so the run's ~20 creates (plus other suites before it) never reach the live
30-an-hour limit; before, its last section got 429s. Result on 1918f75 + this fix: all checks PASS.

Items are made in the page like send.js does (canvas PNG images or a MediaRecorder webm, AES-GCM per part, AAD
"abyss:<i>/<n>", the open proof). Screenshots are measured with Pillow: "dark" = all channels < 40; "mark" =
watermark pixels (near-white or the orange headline); "faint" = the quiet grey watermark over black (14-30% white);
"colour" = near the part's test colour.
Checks: hold to play (3 parts in order with the chosen timing, then Done quietly; passed parts wiped and not
re-fetchable); no controls; arrows do nothing; lift mid-album, a drag, pointercancel, blur and a second screen
burn at once with the big watermark screen; a video part plays to its end before the next part; video elements
have no cast/PiP/download; hold off plays by itself; the #k= key stays in the address bar until the item plays
(and leaves it on a burn before playing); the Android gate (2026-11-24: any Chromium private tab passes: Chrome,
Brave with navigator.brave and its fixed 2 GiB quota, Edge, Samsung, each in a real in-memory Playwright context;
Chrome and Brave in a real on-disk profile, Firefox, and a disk-sized quota are gated with a Copy link button and
the #k= link still in the address bar, and the view is NOT spent); a second
screen at start refuses without spending; the send page strips EXIF/GPS, stamps the label, asks for a 6-8 digit
PIN and says the honest lines; PIN (split key): sent from the page with a 6-digit PIN, opened with a wrong PIN
(counted, not spent) and then the right one. Prints PASS/FAIL; exit 1 if any fail.
"""
import base64
import io
import json
import os
import sys
import tempfile
import time

from PIL import Image
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18312").rstrip("/")
ADMIN = "pw@example.test"
R, G, B = (230, 40, 40), (40, 200, 60), (40, 90, 230)
ok_all = True
UA_CHROME = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
             "Chrome/142.0.0.0 Mobile Safari/537.36")
UA_FIREFOX = "Mozilla/5.0 (Android 14; Mobile; rv:140.0) Gecko/140.0 Firefox/140.0"
UA_SAMSUNG = ("Mozilla/5.0 (Linux; Android 14; SM-S921B) AppleWebKit/537.36 (KHTML, like Gecko) "
              "SamsungBrowser/28.0 Chrome/130.0.0.0 Mobile Safari/537.36")
UA_EDGE = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
           "Chrome/142.0.0.0 Mobile Safari/537.36 EdgA/142.0.0.0")
GATE_TEXT = ("Open this in a private tab (Chrome Incognito, Brave Private, Edge InPrivate or Samsung Secret mode), "
             "then paste the link.")


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + extra + "]") if extra else ""), flush=True)


MAKE_JS = """async ([admin, specs, opts]) => {
  const b64u = b => { let s = ""; for (const x of new Uint8Array(b)) s += String.fromCharCode(x);
    return btoa(s).replace(/\\+/g, "-").replace(/\\//g, "_").replace(/=+$/, ""); };
  const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
  const key = crypto.getRandomValues(new Uint8Array(32));
  const ck = await crypto.subtle.importKey("raw", key, "AES-GCM", false, ["encrypt"]);
  const body = [], parts = [], n = specs.length;
  for (let i = 0; i < n; i++) {
    const sp = specs[i]; let bytes, mime, type;
    if (sp.kind === "video") {
      const c = document.createElement("canvas"); c.width = 320; c.height = 240; const x = c.getContext("2d");
      const rec = new MediaRecorder(c.captureStream(30), {mimeType: "video/webm"}), chunks = [];
      rec.ondataavailable = e => chunks.push(e.data); rec.start(100); const t0 = performance.now();
      await new Promise(res => { const f = () => { x.fillStyle = "rgb(" + sp.colour.join(",") + ")"; x.fillRect(0, 0, 320, 240);
        x.fillStyle = "#000"; x.fillRect(((performance.now() - t0) / 8) % 300, 0, 20, 20);
        if (performance.now() - t0 < sp.ms) requestAnimationFrame(f); else { rec.onstop = res; rec.stop(); } }; f(); });
      bytes = new Uint8Array(await new Blob(chunks).arrayBuffer()); mime = "video/webm"; type = "video";
    } else {
      const c = new OffscreenCanvas(800, 600), x = c.getContext("2d");
      x.fillStyle = "rgb(" + sp.colour.join(",") + ")"; x.fillRect(0, 0, 800, 600);
      bytes = new Uint8Array(await (await c.convertToBlob({type: "image/png"})).arrayBuffer()); mime = "image/png"; type = "image";
    }
    const m = new TextEncoder().encode(mime), head = new Uint8Array(2);
    new DataView(head.buffer).setUint16(0, m.length);
    const plain = new Uint8Array(2 + m.length + bytes.length); plain.set(head); plain.set(m, 2); plain.set(bytes, 2 + m.length);
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ct = await crypto.subtle.encrypt({name: "AES-GCM", iv, additionalData: new TextEncoder().encode("abyss:" + i + "/" + n)}, ck, plain);
    body.push(iv, ct); parts.push({type, size: 12 + ct.byteLength});
  }
  const base = await crypto.subtle.importKey("raw", key, "HKDF", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info: new TextEncoder().encode("abyss-open")}, base, 256);
  const meta = Object.assign({type: parts[0].type, expiry_hours: 1, view_seconds: "full", recipient: "PW Tester",
    pin_wrapped: false, secure_only: false, hold: true, parts, proof: hex(await crypto.subtle.digest("SHA-256", bits)),
    part_seconds: 3}, opts);
  const r = await fetch("/api/items", {method: "POST", body: new Blob(body),
    headers: {"X-Auth-Email": admin, "X-Abyss-Meta": JSON.stringify(meta), "Content-Type": "application/octet-stream"}});
  const j = await r.json();
  return {status: r.status, id: j.id, frag: b64u(key), opener: hex(bits), err: j.error};
}"""


def stats(png, colour=None):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    im = im.resize((im.width // 4, im.height // 4))
    px = list(im.getdata())
    n = len(px)
    dark = sum(1 for r, g, b in px if r < 40 and g < 40 and b < 40) / n
    mark = sum(1 for r, g, b in px if (r > 170 and g > 170 and b > 170) or (r > 200 and 90 < g < 170 and b < 100)) / n
    orange = sum(1 for r, g, b in px if r > 200 and 90 < g < 170 and b < 100) / n
    faint = sum(1 for r, g, b in px if 25 < min(r, g, b) and max(r, g, b) < 140 and max(r, g, b) - min(r, g, b) < 20) / n
    col = sum(1 for p in px if all(abs(a - b) < 60 for a, b in zip(p, colour))) / n if colour else 0.0
    return {"dark": round(dark, 3), "mark": round(mark, 4), "orange": round(orange, 4), "faint": round(faint, 4),
            "colour": round(col, 3)}


def noise_frac(png, colour):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = im.size
    px = list(im.crop((w // 2 - 60, h // 2 - 60, w // 2 + 60, h // 2 + 60)).getdata())
    return sum(1 for p in px if max(abs(a - b) for a, b in zip(p, colour)) > 12) / len(px)


def note_for(page, oid):
    rows = page.evaluate("""async a => (await (await fetch("/api/items", {headers: {"X-Auth-Email": a}})).json()).items""", ADMIN)
    return next((r for r in rows if r["id"] == oid[:6]), None)


def make(page, specs, **opts):
    page.goto(BASE + "/healthz")
    r = page.evaluate(MAKE_JS, [ADMIN, specs, opts])
    assert r["status"] == 200, r
    return r


def img(c):
    return {"kind": "image", "colour": list(c)}


def open_view(page, item):
    page.goto(BASE + "/v/" + item["id"] + "#k=" + item["frag"])
    page.wait_for_selector("#open:not(.hidden)", timeout=15000)
    page.click("#open")
    page.wait_for_selector("#stage:not(.hidden)", timeout=15000)
    time.sleep(1.8)                                  # past the 1.5 s resize grace


def press(page):
    vp = page.viewport_size
    page.mouse.move(vp["width"] / 2, vp["height"] / 2)
    page.mouse.down()


def state(page, oid):
    return page.evaluate("async id => (await fetch('/api/items/' + id)).status", oid)


def burned_screen(page, colour):
    s = stats(page.screenshot(), colour)
    return s["dark"] > 0.5 and s["orange"] > 0.0005 and s["colour"] < 0.02, s


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1000, "height": 760})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    # 1. album of 3, hold to play 3 s each: black before the hold, then R, G, B in order, then Done quietly.
    item = make(page, [img(R), img(G), img(B)])
    open_view(page, item)
    check("#k= still in the address bar after View once, before the hold (not playing yet)", "#k=" in page.url)
    s = stats(page.screenshot(), R)
    check("not held: black with a quiet watermark, no photo, no 'captured' screen",
          s["dark"] > 0.55 and s["faint"] > 0.002 and s["colour"] < 0.05 and s["orange"] < 0.0005, json.dumps(s))
    check("no buttons or controls in the viewer", page.evaluate(
        "() => [...document.querySelectorAll('button,input,a,[controls],#prev,#next,#close,#count')].filter(e => e.offsetParent).length") == 0)
    press(page)
    t0 = time.time()
    seen = []
    nf = 0.0
    for i, (col, at) in enumerate([(R, 1.2), (G, 4.2), (B, 7.2)]):
        time.sleep(max(0, at - (time.time() - t0)))
        shot = page.screenshot()
        seen.append((page.evaluate("() => window.__abyssPart"), stats(shot, col)["colour"]))
        if i == 0:
            nf = noise_frac(shot, R)
    check("playing: the #k= key has left the address bar", "#k=" not in page.url and "/v/" in page.url)
    check("held: plays part 1, 2, 3 in order, 3 s each", [x[0] for x in seen] == [0, 1, 2] and all(x[1] > 0.3 for x in seen),
          str(seen))
    check("flicker: a held screenshot is a noisy frame", nf > 0.3, "noisy share %.2f" % nf)
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowRight")
    time.sleep(0.2)
    check("arrow keys do nothing (still part 3, not burned)", page.evaluate("() => window.__abyssPart") == 2
          and not page.is_visible("#void"))
    page.wait_for_selector("#void", timeout=6000)
    page.mouse.up()
    check("after the last part: ends quietly with Done.", page.text_content("#void") == "Done.")
    time.sleep(0.6)
    n = note_for(page, item["id"])
    check("note: done, 3 of 3 passed, no burn reason", n and n["state"] == "done" and n["parts_passed"] == 3
          and not n["burn_reasons"], json.dumps(n))
    st = page.evaluate("async ([id, o]) => (await fetch('/api/items/' + id + '/open', {method: 'POST', headers: {'X-Abyss-Proof': o}})).status",
                       [item["id"], item["opener"]])
    check("a passed part can't be fetched again (open -> 410)", st == 410)

    # 2. lift mid-album burns the whole album at once, big watermark screen
    item = make(page, [img(R), img(G)], part_seconds=5)
    open_view(page, item)
    press(page)
    time.sleep(1.2)
    page.mouse.up()
    time.sleep(0.4)
    okb, s = burned_screen(page, R)
    wiped = page.evaluate("() => window.__abyssWiped || 0")
    time.sleep(0.5)
    n = note_for(page, item["id"])
    check("lift before the end: big 'captured' watermark screen, no photo", okb, json.dumps(s))
    check("lift: burned with reason lifted, the part wiped", n and n["state"] == "burned" and n["burn_reasons"][:1] == ["lifted"]
          and wiped >= 1, json.dumps(n))

    # 2b. a burn before playing (blur while waiting for the hold) also drops the key from the address bar
    item = make(page, [img(R)], part_seconds=5)
    open_view(page, item)
    before = "#k=" in page.url
    page.evaluate("() => window.dispatchEvent(new Event('blur'))")
    time.sleep(0.4)
    check("burn before playing: #k= was in the address bar, and is gone after the burn", before and "#k=" not in page.url,
          page.url.split("#")[0])

    # 3. a drag on the media burns
    item = make(page, [img(B)], part_seconds=10)
    open_view(page, item)
    press(page)
    time.sleep(0.8)
    vp = page.viewport_size
    page.mouse.move(vp["width"] / 2 + 120, vp["height"] / 2, steps=6)
    time.sleep(0.4)
    page.mouse.up()
    time.sleep(0.4)
    n = note_for(page, item["id"])
    check("drag (a swipe): burned at once, reason drag", n and n["burn_reasons"][:1] == ["drag"], json.dumps(n))

    # 4. pointercancel (an assistant overlay such as Circle to Search cancels the touch) burns
    item = make(page, [img(G)], part_seconds=10)
    open_view(page, item)
    press(page)
    time.sleep(0.8)
    page.evaluate("() => document.getElementById('stage').dispatchEvent(new PointerEvent('pointercancel', {pointerId: 1, bubbles: true, pointerType: 'mouse'}))")
    time.sleep(0.4)
    okb, s = burned_screen(page, G)
    page.mouse.up()
    time.sleep(0.4)
    n = note_for(page, item["id"])
    check("pointercancel: big watermark screen, burned with reason pointercancel", okb and n
          and n["burn_reasons"][:1] == ["pointercancel"], json.dumps([s, n]))

    # 5. blur while held burns
    item = make(page, [img(R)], part_seconds=10)
    open_view(page, item)
    press(page)
    time.sleep(0.6)
    page.evaluate("() => window.dispatchEvent(new Event('blur'))")
    time.sleep(0.4)
    okb, s = burned_screen(page, R)
    page.mouse.up()
    time.sleep(0.4)
    n = note_for(page, item["id"])
    check("blur: big watermark screen, burned with reason blur", okb and n and n["burn_reasons"][:1] == ["blur"], json.dumps([s, n]))

    # 6. a video part plays to its end before the next part; no cast / PiP / download
    item = make(page, [{"kind": "video", "colour": list(R), "ms": 2500}, img(G)])
    open_view(page, item)
    press(page)
    time.sleep(0.8)
    attrs = page.evaluate("""() => { const v = document.querySelector('#stage video');
      return v ? [v.getAttribute('controlsList'), v.disablePictureInPicture, v.disableRemotePlayback, v.muted] : null; }""")
    check("video element: controlsList nodownload noremoteplayback, no PiP, no remote playback, sound on",
          attrs == ["nodownload noremoteplayback", True, True, False], str(attrs))
    t0 = time.time()
    switch = None
    while time.time() - t0 < 8:
        if page.evaluate("() => window.__abyssPart") == 1:
            switch = time.time() - t0 + 0.8
            break
        time.sleep(0.1)
    check("video part played to its end (~2.5 s) before part 2", switch is not None and switch >= 2.2,
          "switched after %s s" % (round(switch, 2) if switch else None))
    time.sleep(0.5)
    s = stats(page.screenshot(), G)
    check("then the photo part shows", s["colour"] > 0.3, json.dumps(s))
    page.wait_for_selector("#void", timeout=8000)
    page.mouse.up()

    # 7. hold off: plays by itself and ends quietly
    item = make(page, [img(G)], hold=False)
    open_view(page, item)
    s = stats(page.screenshot(), G)
    check("hold off: the photo shows without a hold", s["colour"] > 0.3, json.dumps(s))
    page.wait_for_selector("#void", timeout=6000)
    time.sleep(0.5)
    n = note_for(page, item["id"])
    check("hold off: ends quietly after its 3 s (note done, no reason)", n and n["state"] == "done" and not n["burn_reasons"],
          json.dumps(n))

    # 8. second screen: refused at start without spending the view; appearing during the view burns
    sc = browser.new_context(viewport={"width": 1000, "height": 760})
    sc.add_init_script("Object.defineProperty(Screen.prototype, 'isExtended', {get() { return !!window.__ext; }, configurable: true});")
    sp = sc.new_page()
    item = make(sp, [img(R)], part_seconds=10)
    sp.close()
    sp = sc.new_page()
    sp.add_init_script("window.__ext = true;")
    sp.goto(BASE + "/v/" + item["id"] + "#k=" + item["frag"])
    time.sleep(2)
    check("second screen at start: 'Disconnect the second screen or projector...', view not spent",
          "second screen or projector" in (sp.text_content("#line") or "") and state(sp, item["id"]) == 200,
          sp.text_content("#line") or "")
    sp.close()
    sp = sc.new_page()
    sp.goto(BASE + "/v/" + item["id"] + "#k=" + item["frag"])
    sp.wait_for_selector("#open:not(.hidden)")
    sp.click("#open")
    sp.wait_for_selector("#stage:not(.hidden)")
    time.sleep(1.8)
    press(sp)
    time.sleep(0.5)
    sp.evaluate("() => { window.__ext = true; }")
    time.sleep(0.9)
    sp.mouse.up()
    time.sleep(0.4)
    n = note_for(sp, item["id"])
    check("second screen during the view: burned within 1 s, reason second-screen", n and n["burn_reasons"][:1] == ["second-screen"],
          json.dumps(n))
    sc.close()

    # 9. Android gate: any Chromium private tab passes; the gate never spends the view. "private" contexts are
    # Playwright's normal new_context (an off-the-record profile: IndexedDB in memory, as in Incognito); "disk" is
    # launch_persistent_context (a real on-disk profile, as a normal tab). The IndexedDB timing is real in both.
    def gate_case(ua, disk=False, quota=None, brave=False):
        opts = dict(viewport={"width": 412, "height": 860}, user_agent=ua, is_mobile=True, has_touch=True)
        prof = tempfile.mkdtemp(prefix="abyss-pw-prof-") if disk else None
        g = p.chromium.launch_persistent_context(prof, channel="chrome", headless=True, **opts) if disk             else browser.new_context(**opts)
        g.grant_permissions(["clipboard-read", "clipboard-write"], origin=BASE)
        js = ""
        if quota is not None:
            js += "navigator.storage.estimate = async () => ({quota: %d, usage: 0});" % quota
        if brave:
            js += "Object.defineProperty(Navigator.prototype, 'brave', {get() { return {isBrave: async () => true}; }, configurable: true});"
        if js:
            g.add_init_script(js)
        gp = g.new_page()
        it = make(gp, [img(R)])
        link = BASE + "/v/" + it["id"] + "#k=" + it["frag"]
        gp.goto(link)
        gp.wait_for_function("() => !document.getElementById('gate').classList.contains('hidden') || "
                             "!document.getElementById('open').classList.contains('hidden')", timeout=20000)
        gated = gp.is_visible("#gate")
        res = {"gated": gated, "open": gp.is_visible("#open"), "state": state(gp, it["id"]), "url_key": "#k=" in gp.url,
               "signals": gp.evaluate("() => window.__abyssGate || null"), "idb_ratio": gp.evaluate("() => window.__abyssIdb || null")}
        if gated:
            res["text_ok"] = GATE_TEXT in (gp.text_content("#gate") or "")
            gp.click("#copyLink")
            time.sleep(0.4)
            res["copied_ok"] = gp.evaluate("() => navigator.clipboard.readText()") == link and                 "new private tab" in gp.text_content("#gateMsg")
        g.close()
        return res

    MB, GB = 1048576, 1073741824
    for label, ua, kw in (("Chrome Incognito (real Chrome quota: usage + 10 GiB)", UA_CHROME, {}),
                          ("Brave Private (navigator.brave, fixed 2 GiB quota)", UA_CHROME, {"brave": True, "quota": 2 * GB}),
                          ("Edge InPrivate", UA_EDGE, {}),
                          ("Samsung Internet Secret mode", UA_SAMSUNG, {})):
        r = gate_case(ua, **kw)
        check("Android %s: passes (View once shown), view not spent" % label,
              not r["gated"] and r["open"] and r["state"] == 200, json.dumps(r))
    for label, ua, kw in (("Chrome normal tab (on-disk profile)", UA_CHROME, {"disk": True}),
                          ("Brave normal tab (on-disk profile, navigator.brave, 2 GiB)", UA_CHROME,
                           {"disk": True, "brave": True, "quota": 2 * GB}),
                          ("Firefox private", UA_FIREFOX, {"quota": 100 * MB}),
                          ("Chrome with a disk-sized quota (old Chrome normal tab)", UA_CHROME, {"quota": 100 * GB})):
        r = gate_case(ua, **kw)
        check("Android %s: gated with the private-tab text, #k= still in the address bar, Copy link works; view NOT spent"
              % label, r["gated"] and not r["open"] and r["state"] == 200 and r["url_key"] and r.get("text_ok")
              and r.get("copied_ok"), json.dumps(r))

    # 10. the send page: passphrase rule, honest lines, photos re-drawn (no EXIF/GPS) with the label stamped
    sctx = browser.new_context(viewport={"width": 1000, "height": 900}, extra_http_headers={"X-Auth-Email": ADMIN})
    snd = sctx.new_page()
    snd.on("pageerror", lambda e: errors.append(str(e)))
    snd.goto(BASE + "/new")
    body = snd.text_content("body")
    check("send page: 'Anyone with the link can save the original unless you choose Stream only'",
          "Anyone with the link can save the original unless you choose Stream only" in body)
    check("send page: 'On Android, a private tab blocks screenshots.'", "On Android, a private tab blocks screenshots." in body)
    # 2026-11-24 audit batch reworded the Stream only note (send.html); checked against live /new (same md5).
    check("send page: Stream only note says the NUC decrypts and shows the media",
          "Not end-to-end encrypted: the key goes to the NUC, which decrypts and shows the media; "
          "the recipient gets only a video stream." in body)
    tmp = tempfile.mkdtemp(prefix="abyss-pw-")
    jpg = os.path.join(tmp, "gps.jpg")
    im = Image.new("RGB", (1200, 800), G)
    exif = Image.Exif()
    exif[0x010F] = "PW-CAMERA-MAKER"
    gps = exif.get_ifd(0x8825)
    gps.update({1: "N", 2: (40.0, 42.0, 51.0), 3: "W", 4: (74.0, 0.0, 21.0)})
    im.save(jpg, "JPEG", exif=exif.tobytes())
    raw = open(jpg, "rb").read()
    check("test photo really carries EXIF (maker + GPS)", b"PW-CAMERA-MAKER" in raw and b"Exif" in raw[:64])
    snd.set_input_files("#file", [jpg])
    snd.fill("#to", "Stamp Label")
    snd.fill("#pin", "12ab")
    snd.click("#go")
    time.sleep(0.4)
    # audit #9 (2026-11-24): no 4-digit PINs any more; send.js says "A PIN is 6 to 8 digits."
    check("a PIN that is not 6-8 digits is refused, and the page says why", "6 to 8 digits" in snd.text_content("#msg"))
    snd.fill("#pin", "")
    snd.click("#go")
    snd.wait_for_selector("#done:not(.hidden)", timeout=30000)
    link = snd.input_value("#out")
    oid = link.split("/v/")[1].split("#")[0]
    frag = link.split("#k=")[1]
    out = snd.evaluate("""async ([id, k]) => {
      const un = s => { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "=";
        return Uint8Array.from(atob(s), c => c.charCodeAt(0)); };
      const raw = un(k), hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
      const base = await crypto.subtle.importKey("raw", raw, "HKDF", false, ["deriveBits"]);
      const proof = hex(await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info: new TextEncoder().encode("abyss-open")}, base, 256));
      const info = await (await fetch("/api/items/" + id)).json();
      const buf = new Uint8Array(await (await fetch("/api/items/" + id + "/open", {method: "POST", headers: {"X-Abyss-Proof": proof}})).arrayBuffer());
      const ck = await crypto.subtle.importKey("raw", raw, "AES-GCM", false, ["decrypt"]);
      const p = buf.subarray(0, info.parts[0].size);
      const plain = new Uint8Array(await crypto.subtle.decrypt({name: "AES-GCM", iv: p.slice(0, 12), additionalData: new TextEncoder().encode("abyss:0/1")}, ck, p.subarray(12)));
      const n = new DataView(plain.buffer).getUint16(0);
      let s = ""; for (const x of plain.subarray(2 + n)) s += String.fromCharCode(x);
      return {mime: new TextDecoder().decode(plain.subarray(2, 2 + n)), b64: btoa(s)};
    }""", [oid, frag])
    data = base64.b64decode(out["b64"])
    pim = Image.open(io.BytesIO(data))
    no_exif = not pim.getexif() and b"PW-CAMERA-MAKER" not in data and b"Exif" not in data[:200]
    pim = pim.convert("RGB")
    corner = pim.crop((0, int(pim.height * 0.9), int(pim.width * 0.4), pim.height))
    bright = sum(1 for px in corner.getdata() if min(px) > 170) / (corner.width * corner.height)
    check("sent photo: re-drawn JPEG, no EXIF / GPS / maker left", out["mime"] == "image/jpeg" and no_exif,
          "mime %s, %d bytes" % (out["mime"], len(data)))
    check("sent photo: the label + date are stamped small but visible (bottom-left)", 0.002 < bright < 0.3 and pim.size == (1200, 800),
          "stamp pixels %.4f" % bright)
    vid = os.path.join(tmp, "clip.webm")
    open(vid, "wb").write(b"\x1a\x45\xdf\xa3" + b"\x00" * 64)
    snd.goto(BASE + "/new")
    snd.set_input_files("#file", [vid])
    check("a video picked: the page warns that location tags may remain", snd.is_visible("#videoNote")
          and "location tags" in snd.text_content("#videoNote"))

    # 11. PIN (split key): send with a 6-digit PIN from the page, open with a wrong PIN, then the right one
    snd.goto(BASE + "/new")
    check("send page: 'PIN (optional)' and the one-line rule; no passphrase option",
          "6-digit PIN: 5 wrong tries in a row burns it (a shareable link locks). Send the PIN separately."
          in snd.text_content("body")
          and "Passphrase" not in snd.text_content("body") and snd.get_attribute("#pin", "inputmode") == "numeric")
    png = os.path.join(tmp, "pin.png")
    Image.new("RGB", (800, 600), B).save(png)
    snd.set_input_files("#file", [png])
    snd.fill("#to", "PIN Tester")
    snd.fill("#pin", "123456")
    snd.click("#go")
    snd.wait_for_selector("#done:not(.hidden)", timeout=30000)
    link = snd.input_value("#out")
    poid, pfrag = link.split("/v/")[1].split("#")[0], link.split("#k=")[1]
    check("PIN link: the fragment is K1 only (43 characters), and the note says to send the PIN separately",
          len(pfrag) == 43 and "Send the PIN separately" in snd.text_content("#note"), pfrag[:4] + "...")
    pinfo = snd.evaluate("async id => (await fetch('/api/items/' + id)).json()", poid)
    check("PIN item info: pin, salt, 600000 iterations; nothing else of the PIN",
          pinfo.get("pin") is True and len(pinfo.get("pin_salt", "")) == 32 and pinfo.get("pin_iter") == 600000
          and not any(k in json.dumps(pinfo) for k in ("k2", "verifier", "tries")), json.dumps(pinfo))
    vctx = browser.new_context(viewport={"width": 1000, "height": 760})
    vp = vctx.new_page()
    vp.on("pageerror", lambda e: errors.append(str(e)))
    vp.goto(BASE + "/v/" + poid + "#k=" + pfrag)
    vp.wait_for_selector("#pinBox:not(.hidden)", timeout=15000)
    check("viewer: asks for the PIN (numeric), no separate 'View once' button", vp.is_visible("#pin")
          and not vp.is_visible("#open") and vp.get_attribute("#pin", "inputmode") == "numeric")
    vp.fill("#pin", "000000")
    vp.click("#unlock")
    vp.wait_for_function("() => /doesn't match/.test(document.getElementById('pinMsg').textContent)", timeout=20000)
    check("wrong PIN: 'That PIN doesn't match. 4 tries left.', the view NOT spent",
          "4 tries left" in vp.text_content("#pinMsg") and state(vp, poid) == 200 and vp.is_enabled("#unlock"),
          vp.text_content("#pinMsg"))
    vp.fill("#pin", "123456")
    vp.click("#unlock")
    vp.wait_for_selector("#stage:not(.hidden)", timeout=20000)
    time.sleep(1.8)
    press(vp)
    time.sleep(1.5)
    s = stats(vp.screenshot(), B)
    check("right PIN: opens (K2 from the server + K1 from the link) and the photo shows while held", s["colour"] > 0.3,
          json.dumps(s))
    vp.wait_for_selector("#void", timeout=9000)
    vp.mouse.up()
    time.sleep(0.6)
    n = note_for(vp, poid)
    check("PIN item: ends quietly with Done.; the note says done, PIN, 1 wrong try", vp.text_content("#void") == "Done."
          and n and n["state"] == "done" and n["pin"] is True and n["pin_tries"] == 1 and not n["burn_reasons"], json.dumps(n))
    vctx.close()
    sctx.close()
    check("no page errors", not errors, "; ".join(errors[:3]))
    browser.close()
print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
