#!/usr/bin/env python3
"""test_stream_pw.py - Abyss Stream end to end (Playwright + real Chrome on the PC), 2026-11-24.

Against the SANDBOX only (compose project abyssrb-sb on the NUC), through its Caddy (the /rb/* forward_auth route):

    ssh -N -L 18312:127.0.0.1:8312 server@100.64.0.10
    python test_stream_pw.py http://127.0.0.1:18312

Items are made in the page like send.js does (canvas PNG images, AES-GCM per part, AAD, the open proof), as the sandbox
admin (the sandbox Caddy adds the proxy secret). It also reads `docker stats` of the members over ssh, so the report
has idle / in-session / after-recycle numbers. Last case: a Stream-only item with a PIN, sent from the page
(wrong PIN, then right). Prints PASS/FAIL; exit 1 if any fail.
"""
import io
import json
import subprocess
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18312").rstrip("/")
NUC = "server@100.64.0.10"
ADMIN = "pw@example.test"
RED, GREEN = (230, 40, 40), (40, 200, 60)
ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + extra + "]") if extra else ""), flush=True)


def stats():
    """{name: (MiB used, CPU %, pids, started at)} for the sandbox members."""
    fmt = "{{.Name}} {{.MemUsage}} {{.CPUPerc}} {{.PIDs}}"
    out = subprocess.run(["ssh", NUC, "docker stats --no-stream --format '%s' $(docker ps -q --filter "
                          "label=com.docker.compose.project=abyssrb-sb --filter "
                          "label=com.docker.compose.service=abyss-rb); docker ps --filter "
                          "label=com.docker.compose.service=abyss-rb --filter label=com.docker.compose.project=abyssrb-sb "
                          "--format '{{.Names}} START {{.Status}}'" % fmt],
                         capture_output=True, text=True, timeout=60).stdout
    res = {}
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 5 and "START" not in p:
            mem = p[1]
            mib = float(mem[:-3]) * (1024 if mem.endswith("GiB") else 1) if mem[-3:] in ("MiB", "GiB") else float(mem[:-3]) / 1024
            res[p[0]] = {"mib": round(mib, 1), "cpu": p[4] if False else p[-2], "pids": int(p[-1])}
        elif "START" in p:
            res.setdefault(p[0], {})["running_for"] = " ".join(p[2:])
    return res


MAKE_JS = """async ([admin, colours, opts]) => {
  const b64u = b => { let s = ""; for (const x of new Uint8Array(b)) s += String.fromCharCode(x);
    return btoa(s).replace(/\\+/g, "-").replace(/\\//g, "_").replace(/=+$/, ""); };
  const hex = b => Array.from(new Uint8Array(b), x => x.toString(16).padStart(2, "0")).join("");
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
  const base = await crypto.subtle.importKey("raw", key, "HKDF", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info: new TextEncoder().encode("abyss-open")}, base, 256);
  const proof = hex(await crypto.subtle.digest("SHA-256", bits));
  const meta = Object.assign({type: "image", expiry_hours: 1, view_seconds: "full", recipient: "PW Stream", pin_wrapped: false,
                secure_only: false, hold: true, parts, proof, part_seconds: 3}, opts);
  const r = await fetch("/api/items", {method: "POST", body: new Blob(body),
    headers: {"X-Auth-Email": admin, "X-Abyss-Meta": JSON.stringify(meta), "Content-Type": "application/octet-stream"}});
  const j = await r.json();
  return {status: r.status, id: j.id, frag: b64u(key), opener: hex(bits), err: j.error};
}"""


def shot_stats(png, colour):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    im = im.resize((im.width // 4, im.height // 4))
    px = list(im.getdata())
    n = len(px)
    dark = sum(1 for r, g, b in px if r < 40 and g < 40 and b < 40) / n
    col = sum(1 for p in px if all(abs(a - b) < 70 for a, b in zip(p, colour))) / n
    return {"dark": round(dark, 3), "colour": round(col, 3)}


def note_for(page, oid):
    rows = page.evaluate("""async a => (await (await fetch("/api/items", {headers: {"X-Auth-Email": a}})).json()).items""", ADMIN)
    return next((r for r in rows if r["id"] == oid[:6]), None)


def make(page, colours, **opts):
    page.goto(BASE + "/healthz")
    r = page.evaluate(MAKE_JS, [ADMIN, [list(c) for c in colours], opts])
    assert r["status"] == 200, r
    return r


def start_stream(page, item):
    page.goto(BASE + "/v/" + item["id"] + "#k=" + item["frag"])
    page.wait_for_selector("#open:not(.hidden)", timeout=15000)
    page.click("#open")
    page.wait_for_function("() => window.__abyssRfb === 'connected'", timeout=30000)
    time.sleep(6)                                     # the member's Chromium loads the viewer (black, "Hold to play")


def center(page):
    vp = page.viewport_size
    return vp["width"] / 2, vp["height"] / 2


with sync_playwright() as p:
    idle = stats()
    check("idle members: under 30 MiB each, supervisor only (<= 3 pids)",
          idle and all(v.get("mib", 999) < 30 and v.get("pids", 99) <= 3 for v in idle.values()), json.dumps(idle))
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 900, "height": 700})
    page = ctx.new_page()
    ws_frames = {"n": 0, "bytes": 0}
    page.on("websocket", lambda ws: ws.on("framereceived", lambda f: ws_frames.update(n=ws_frames["n"] + 1,
                                                                                      bytes=ws_frames["bytes"] + len(f))))
    got_bodies = []
    page.on("response", lambda r: got_bodies.append((r.url, r.status)))

    # 1. one photo, stream only, hold to play 5 s: black before the hold, the photo while held, then Done.
    item = make(page, [RED], stream=True, part_seconds=5)
    st = page.evaluate("async id => (await fetch('/api/items/' + id + '/open', {method: 'POST'})).status", item["id"])
    check("stream item: an outside /open -> 403 (the file never goes to a browser)", st == 403)
    start_stream(page, item)
    s = shot_stats(page.screenshot(), RED)
    check("stream connected: black 'hold to play' picture, no photo yet", s["dark"] > 0.5 and s["colour"] < 0.05, json.dumps(s))
    x, y = center(page)
    page.mouse.move(x, y)
    page.mouse.down()
    time.sleep(1.6)
    s = shot_stats(page.screenshot(), RED)
    busy = stats()
    check("held: the photo's pixels arrive through the VNC stream (canvas)", s["colour"] > 0.2, json.dumps(s))
    check("in session: one member under 512 MiB, the other idle", any(v.get("mib", 0) > 60 for v in busy.values())
          and all(v.get("mib", 999) < 512 for v in busy.values()), json.dumps(busy))
    check("no media/ciphertext response reached this browser (only the websocket)",
          not any("/open" in u and c == 200 for u, c in got_bodies) and ws_frames["bytes"] > 10000,
          "ws frames %d, %d bytes" % (ws_frames["n"], ws_frames["bytes"]))
    check("no buttons or controls on the stream view", page.evaluate(
        "() => [...document.querySelectorAll('button,input,a,[controls]')].filter(e => e.offsetParent).length") == 0)
    time.sleep(4.5)                                   # the 5 s part ends while still held -> done
    page.mouse.up()
    page.wait_for_selector("#void", timeout=15000)
    check("after the last part: the stream closes and the page says Done.", page.text_content("#void") == "Done.")
    time.sleep(1)
    n = note_for(page, item["id"])
    check("note: done, stream, 1 of 1 passed, no burn reason", n and n["state"] == "done" and n["stream"]
          and n["parts_passed"] == 1 and not n["burn_reasons"], json.dumps(n))
    st = page.evaluate("async ([id, o]) => (await fetch('/api/items/' + id + '/stream', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Abyss-Proof': o}, body: '{}'})).status",
                       [item["id"], item["opener"]])
    check("second open of the same link -> 410", st == 410)
    time.sleep(10)
    after = stats()
    check("after the view: the member exited and a fresh one is idle again (< 30 MiB, restarted seconds ago)",
          all(v.get("mib", 999) < 30 for v in after.values()) and any("second" in v.get("running_for", "") for v in after.values()),
          json.dumps(after))

    # 2. lifting the finger mid-album through the stream burns it (the member's viewer and this page both see it)
    item = make(page, [RED, GREEN], stream=True, part_seconds=5)
    start_stream(page, item)
    page.mouse.move(x, y)
    page.mouse.down()
    time.sleep(1.5)
    page.mouse.up()
    time.sleep(2.5)
    n = note_for(page, item["id"])
    check("lift mid-album over the stream: burned (reason lifted), big watermark screen here",
          n and n["state"] == "burned" and "lifted" in n["burn_reasons"] and page.is_visible("#veil"), json.dumps(n))

    # 3. a window blur on the recipient's page burns and stops the member
    item = make(page, [GREEN], stream=True)
    start_stream(page, item)
    page.evaluate("() => window.dispatchEvent(new Event('blur'))")
    time.sleep(2.5)
    n = note_for(page, item["id"])
    check("blur on the recipient page: burned (blur), stream closed",
          n and n["state"] == "burned" and n["burn_reasons"][:1] == ["blur"] and n["stream_end"] in ("burn", "disconnect"),
          json.dumps(n))

    # 4. both members busy -> "try again in a minute", the third link is not spent
    time.sleep(10)                                   # members from 2 and 3 recycle
    a, b, c3 = make(page, [RED], stream=True), make(page, [RED], stream=True), make(page, [RED], stream=True)
    pages = []
    for it in (a, b):
        pg = ctx.new_page()
        start_stream(pg, it)
        pages.append(pg)
    page.goto(BASE + "/v/" + c3["id"] + "#k=" + c3["frag"])
    page.wait_for_selector("#open:not(.hidden)")
    page.click("#open")
    page.wait_for_function("() => document.getElementById('title').textContent === 'Busy'", timeout=20000)
    info = page.evaluate("async id => (await fetch('/api/items/' + id)).status", c3["id"])
    check("2 members busy: third stream says Busy / try again in a minute, and is still unopened",
          "minute" in page.text_content("#line") and info == 200, page.text_content("#line"))
    for pg in pages:
        pg.close()

    # 5. PIN on a stream item (split key): sent from the page with Stream only + a 6-digit PIN; a wrong PIN is
    # counted and starts nothing; the right PIN starts the stream, and K2 reaches only the member (its own /open).
    time.sleep(12)                                   # the two busy members recycle
    import os
    import tempfile
    tmp = tempfile.mkdtemp(prefix="abyss-spw-")
    png = os.path.join(tmp, "green.png")
    Image.new("RGB", (800, 600), GREEN).save(png)
    sctx = browser.new_context(viewport={"width": 900, "height": 900}, extra_http_headers={"X-Auth-Email": ADMIN})
    snd = sctx.new_page()
    snd.goto(BASE + "/new")
    snd.set_input_files("#file", [png])
    snd.fill("#to", "PW Stream PIN")
    snd.fill("#pin", "246813")
    snd.check("#stream")
    snd.click("#go")
    snd.wait_for_selector("#done:not(.hidden)", timeout=30000)
    link = snd.input_value("#out")
    sctx.close()
    poid, pfrag = link.split("/v/")[1].split("#")[0], link.split("#k=")[1]
    pp = ctx.new_page()
    seen = []
    pp.on("response", lambda r: seen.append((r.url, r.status)))
    pp.goto(BASE + "/v/" + poid + "#k=" + pfrag)
    pp.wait_for_selector("#pinBox:not(.hidden)", timeout=15000)
    pp.fill("#pin", "111111")
    pp.click("#unlock")
    pp.wait_for_function("() => /doesn't match/.test(document.getElementById('pinMsg').textContent)", timeout=20000)
    idle2 = stats()
    check("PIN stream: a wrong PIN says so, starts no member and does not spend it",
          "4 tries left" in pp.text_content("#pinMsg") and all(v.get("mib", 999) < 30 for v in idle2.values())
          and pp.evaluate("async id => (await fetch('/api/items/' + id)).status", poid) == 200,
          pp.text_content("#pinMsg") + " " + json.dumps(idle2))
    pp.fill("#pin", "246813")
    pp.click("#unlock")
    pp.wait_for_function("() => window.__abyssRfb === 'connected'", timeout=30000)
    time.sleep(6)
    x, y = center(pp)
    pp.mouse.move(x, y)
    pp.mouse.down()
    time.sleep(1.6)
    s = shot_stats(pp.screenshot(), GREEN)
    check("PIN stream: the right PIN -> the member (K1 + its K2) shows the photo over VNC", s["colour"] > 0.2, json.dumps(s))
    check("PIN stream: no /open answer reached the recipient's page (K2 and the ciphertext stay with the member)",
          not any("/open" in u for u, _ in seen))
    pp.wait_for_selector("#void", timeout=15000)
    pp.mouse.up()
    time.sleep(1)
    n = note_for(pp, poid)
    check("PIN stream: done; the note says PIN, 1 wrong try", n and n["state"] == "done" and n["pin"] is True
          and n["pin_tries"] == 1, json.dumps(n))
    browser.close()
print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
