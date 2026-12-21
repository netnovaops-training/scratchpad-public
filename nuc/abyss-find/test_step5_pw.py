#!/usr/bin/env python3
"""test_step5_pw.py - Abyss step 5 browser check (Playwright + real Chrome), 2026-11-24. Same pattern as test_viewer_pw.py.

Runs on the PC against a SANDBOX Abyss container through an SSH tunnel (never the live one):

    # NUC: the abyssrb-sb sandbox (~/sandbox/abyss-rb, compose.sandbox.yml: scratch library + Novashare origin
    # http://localhost:18306), reached through its Caddy (it adds the proxy secret):
    ssh -N -L 18312:127.0.0.1:8312 server@100.64.0.10
    python test_step5_pw.py http://127.0.0.1:18312 <patched intake atomic_ui.py>

1. Library pick -> album: /new shows "From library", lists the scratch library (photos + a video, no .txt), search
   filters by name, two photos are added (local thumbnails), the upload body holds NO library plaintext, and the
   link opens the two photos in order.
2. postMessage handoff: a page on another origin (http://localhost:18306, served here) runs the REAL Novashare
   "Send as Abyss" code, cut out of the patched atomic_ui.py; its button opens /new?from=novashare, Abyss says
   ready, the photos arrive as transferred buffers, the album is sent (again: no plaintext in the upload) and opens.
3. Refused: /new?from=novashare opened with no opener gets nothing from a message of the wrong origin.
"""
import io
import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from PIL import Image
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18305").rstrip("/")
ATOMIC_UI = sys.argv[2] if len(sys.argv) > 2 else "atomic_ui.py"
ADMIN = "pw@example.test"
NOVA = "http://localhost:18306"
LIB_COLOURS = {"red-sunset.png": (230, 40, 40), "green-hill.png": (40, 200, 60), "blue-sea.png": (40, 90, 230)}
HAND_COLOURS = [(240, 200, 30), (200, 40, 200)]
ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + extra + "]") if extra else ""), flush=True)


def colour_share(png, colour):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    im = im.resize((im.width // 4, im.height // 4))
    px = list(im.get_flattened_data())
    return sum(1 for p in px if all(abs(a - b) < 60 for a, b in zip(p, colour))) / len(px)


# The real Novashare code: the "SEND AS ABYSS" block of the patched atomic_ui.py, unchanged.
src = open(ATOMIC_UI, encoding="utf-8").read()
m = re.search(r"(// SEND AS ABYSS.*?addEventListener\('message', onMsg\);\n\};\n)", src, re.S)
assert m, "Send as Abyss block not found in " + ATOMIC_UI
BLOCK = m.group(1)
NOVA_PAGE = ("<!doctype html><meta charset=utf-8><title>Novashare (test)</title><p id=state></p>"
             '<button id=abyss hidden data-to="' + BASE + '">Send as Abyss</button><script>\n"use strict";\n'
             "const $ = id => document.getElementById(id); function say(t) { $('state').textContent = t; }\n"
             + BLOCK +
             "\nwindow.__prep = async cols => { for (let i = 0; i < cols.length; i++) {"
             " const c = new OffscreenCanvas(640, 480), x = c.getContext('2d'); x.fillStyle = 'rgb(' + cols[i].join(',') + ')';"
             " x.fillRect(0, 0, 640, 480); const blob = await c.convertToBlob({type: 'image/png'});"
             " keepMedia({name: 'shared' + i + '.png', type: 'image/png', blob}); }"
             " keepMedia({name: 'note.txt', type: 'text/plain', blob: new Blob(['x'])}); showAbyss();"
             " return media.length; };\n</script>").encode()


class Nova(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(NOVA_PAGE)))
        self.end_headers()
        self.wfile.write(NOVA_PAGE)


nova = HTTPServer(("127.0.0.1", 18306), Nova)
threading.Thread(target=nova.serve_forever, daemon=True).start()


def wait_until(fn, timeout=15):
    """Poll in Python: the Abyss CSP (no unsafe-eval) refuses Playwright's string wait_for_function."""
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.15)
    raise TimeoutError("condition not met in %ss" % timeout)


# 2026-11-24 batch: the sandbox is now compose project abyssrb-sb (its Caddy adds the proxy secret); override with
# ABYSS_SB_CONTAINER for an older one-container sandbox.
SB = ["ssh", "-o", "BatchMode=yes", "server@100.64.0.10", "docker", "exec",
      __import__("os").environ.get("ABYSS_SB_CONTAINER", "abyssrb-sb-abyss-1"), "python", "-c",
      "'import os; b=[open(os.path.join(d,f),\"rb\").read() for d,_,fs in os.walk(\"/data\") for f in fs if f.startswith(\"blob\")]; "
      "print(len(b), sum(len(x) for x in b), sum((b\"IHDR\" in x) or (b\"PNG\" in x) for x in b))'"]


def server_blobs():
    """(blob files, bytes, files holding PNG plaintext markers) in the SANDBOX container's /data (Playwright cannot
    see an XHR Blob body, so the check is made where it matters: what the server stored)."""
    import subprocess
    out = subprocess.run(SB, capture_output=True, text=True, timeout=60).stdout.split()
    return tuple(int(x) for x in out) if len(out) == 3 else (0, 0, -1)


def open_album(page, link, colours):
    """Hold to play (2026-11-24): one hold plays every part by itself, 5 s each (the send page's default), then the
    page ends quietly with Done. A sample is taken 1.5 s into each part."""
    page.goto(link)
    page.click("#open")
    page.wait_for_selector("#stage:not(.hidden)", timeout=15000)
    time.sleep(1.8)
    vp = page.viewport_size
    page.mouse.move(vp["width"] / 2, vp["height"] / 2)
    page.mouse.down()
    t0, seen = time.time(), []
    for i, col in enumerate(colours):
        time.sleep(max(0, 1.5 + 5 * i - (time.time() - t0)))
        seen.append(round(colour_share(page.screenshot(), col), 2))
    page.wait_for_selector("#void", timeout=15000)
    page.mouse.up()
    return seen


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1000, "height": 760}, extra_http_headers={"X-Auth-Email": ADMIN})
    errors = []
    ctx.on("page", lambda pg: pg.on("pageerror", lambda e: errors.append(str(e))))
    viewer_ctx = browser.new_context(viewport={"width": 1000, "height": 760})
    viewer = viewer_ctx.new_page()

    # 1. library pick -> album
    sp = ctx.new_page()
    sp.on("pageerror", lambda e: errors.append(str(e)))
    sp.goto(BASE + "/new")
    sp.wait_for_selector("#libOpen:not(.hidden)", timeout=10000)
    sp.click("#libOpen")
    wait_until(lambda: sp.locator("#libGrid .pick").count() >= 4)
    names = sp.eval_on_selector_all("#libGrid .pick span:last-child", "els => els.map(e => e.textContent)")
    check("From library lists the photos and the video, not the .txt", sorted(names) ==
          sorted(list(LIB_COLOURS) + ["clip.mp4"]), str(names))
    thumbs_ok = sp.evaluate("() => Promise.all([...document.querySelectorAll('#libGrid img')].map(i => i.decode()"
                            ".then(() => i.naturalWidth > 0, () => false)))")
    check("photo tiles have server thumbnails", len(thumbs_ok) == 3 and all(thumbs_ok), str(thumbs_ok))
    sp.fill("#libQ", "SEA")
    wait_until(lambda: sp.locator("#libGrid .pick").count() == 1, 5)
    check("search by name filters the list", sp.text_content("#libGrid .pick span:last-child") == "blue-sea.png")
    sp.fill("#libQ", "")
    wait_until(lambda: sp.locator("#libGrid .pick").count() >= 4, 5)
    sp.click("#libGrid .pick:has-text('red-sunset.png')")
    sp.click("#libGrid .pick:has-text('green-hill.png')")
    check("multi-select: the Add button counts 2", sp.text_content("#libAdd") == "Add 2")
    plain = [sp.evaluate("async n => Array.from(new Uint8Array(await (await fetch('/api/library/file?root=photos&path=' + n)).arrayBuffer()))", n)
             for n in ("red-sunset.png", "green-hill.png")]
    sp.click("#libAdd")
    wait_until(lambda: sp.locator("#thumbs .thumb").count() == 2)
    srcs = sp.eval_on_selector_all("#thumbs img", "els => els.map(e => e.src.slice(0, 5))")
    check("library files added to the album with local blob: thumbnails", srcs == ["blob:", "blob:"], str(srcs))
    sp.fill("#to", "PW Library")
    sp.click("#go")
    sp.wait_for_selector("#done:not(.hidden)", timeout=30000)
    link = sp.input_value("#out")
    nb = server_blobs()
    check("server stored ciphertext only: a blob, no PNG markers (the browser encrypted the library files)",
          nb[0] >= 1 and nb[1] > sum(len(x) for x in plain) and nb[2] == 0, "blobs %d, %d bytes, plain %d" % nb)
    seen = open_album(viewer, link, [LIB_COLOURS["red-sunset.png"], LIB_COLOURS["green-hill.png"]])
    check("library album opens: photo 1 then photo 2", viewer.text_content("#void") == "Done."
          and all(x > 0.3 for x in seen), str(seen))

    # 2. postMessage handoff from the real Novashare code on another origin
    nv = ctx.new_page()
    nv.on("pageerror", lambda e: errors.append(str(e)))
    nv.goto(NOVA + "/sending")
    kept = nv.evaluate("cols => window.__prep(cols)", [list(c) for c in HAND_COLOURS])
    check("Novashare keeps only the photos for Abyss (the .txt is left out)", kept == 2)
    check("the Send as Abyss button shows once the share is done", nv.is_visible("#abyss"))
    with ctx.expect_page(timeout=10000) as pop:
        nv.click("#abyss")
    ab = pop.value
    wait_until(lambda: ab.locator("#thumbs .thumb").count() == 2)
    check("Abyss window opened at /new?from=novashare and got 2 files by postMessage",
          ab.url.startswith(BASE + "/new?from=novashare"))
    wait_until(lambda: "Handed to Abyss" in (nv.text_content("#state") or ""), 5)
    check("Novashare says it handed the files over", "Handed to Abyss" in nv.text_content("#state"))
    check("handshake: Abyss said ready first, then confirmed (msg on its page)", "handed over from Novashare"
          in ab.text_content("#msg"), ab.text_content("#msg"))
    ab.fill("#to", "PW Handoff")
    ab.click("#go")
    ab.wait_for_selector("#done:not(.hidden)", timeout=30000)
    link2 = ab.input_value("#out")
    nb = server_blobs()
    check("handoff: server stored ciphertext only (no PNG markers in any blob)", nb[0] >= 1 and nb[2] == 0,
          "blobs %d, %d bytes, plain %d" % nb)
    seen = open_album(viewer, link2, HAND_COLOURS)
    check("handed-over album opens in order", viewer.text_content("#void") == "Done." and all(x > 0.3 for x in seen),
          str(seen))

    # 3. wrong origin / no opener: nothing is taken
    lone = ctx.new_page()
    lone.goto(BASE + "/new?from=novashare")
    lone.evaluate("""() => { const b = new Uint8Array([137, 80, 78, 71]).buffer;
      window.postMessage({type: 'abyss-files', files: [{name: 'x.png', type: 'image/png', buffer: b}]}, '*', [b]); }""")
    time.sleep(0.6)
    check("a message from the wrong origin / not the opener is ignored", lone.locator("#thumbs .thumb").count() == 0)
    coop = lone.evaluate("async () => (await fetch('/new?from=novashare')).headers.get('cross-origin-opener-policy')")
    check("COOP unsafe-none only on the handoff page", coop == "unsafe-none" and lone.evaluate(
        "async () => (await fetch('/new')).headers.get('cross-origin-opener-policy')") == "same-origin")

    check("no page errors", not errors, "; ".join(errors[:3]))
    browser.close()
nova.shutdown()
print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
