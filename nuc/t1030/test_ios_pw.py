#!/usr/bin/env python3
"""test_ios_pw.py - Abyss on iPhone Safari's engine: Playwright WebKit with the "iPhone 15" device (touch, 393x659
viewport, iOS UA, mobile), 2026-11-24 (Jason: on his iPhone links didn't open, hold-to-view didn't work, PDFs and
videos didn't show). Runs on the PC against a SANDBOX only (compose project abyssios-sb on the NUC):

    ssh server@100.64.0.10 bash ~/sandbox/abyss-safari/sb.sh up
    py -3.14 test_ios_pw.py OUT_DIR [--build PDFJS_MODERN_DIR]   (opens its own ssh tunnel for 18353)

Links are made by Jason's side in Chrome on /new, /album/ (X-Auth-Email; the sandbox Caddy adds the proxy secret);
every recipient is WebKit iPhone. A touch hold is sent as touch PointerEvents on the stage (Playwright has no
touch-hold; the viewer only listens to pointer events). Root causes this guards (README "iPhone Safari"):
  1. pdf.js modern build needs Safari 26.2+ (Map.getOrInsertComputed, Promise.try, Math.sumPrecise unguarded): the
     "iOS 18 engine" runs below delete those in the page AND the worker (route). With --build DIR (the npm
     build/ folder) a CONTROL serves the old modern files: it must FAIL there, proving the emulation sees the bug.
  2. Safari: outerWidth/Height = the whole page view, innerWidth/Height = only the part not under the bars (smaller
     on any zoom): the "docked devtools" check burned every view at once. Emulated with outer = inner + 250.
  3. PIN box 13px ("font:... inherit" is invalid CSS) -> iOS zooms in on it -> the zoom made (2). Now >= 16px.
  4. A touch hold is not a tap for WebKit, so play() with sound was refused: the View once tap now load()s the
     media elements and the viewer reuses them. Checked by instrumenting load()/play(): the element that plays
     was load()ed while navigator.userActivation.isActive. (Playwright WebKit on Windows plays no MP4/MP3 at all,
     NotSupportedError even on a plain page, so real playback is NOT proved here.)
Also: no private-tab gate on iPhone; hold start/lift/burn; PIN and no PIN; shareable photo/PDF/video; zip with
contents list; album link; no page errors, CSP violations or unhandled rejections (WebKit-in-Playwright logs its
OWN "Refused to apply a stylesheet" (its screenshot() injects a <style>, no source file): only that is ignored).
Prints PASS/FAIL; exit 1 if any fail.
"""
import io
import json
import pathlib
import subprocess
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
PORT = 18353
AB = "http://127.0.0.1:%d" % PORT
ADMIN = "pw@example.test"
args = [a for a in sys.argv[1:]]
MODERN = pathlib.Path(args[args.index("--build") + 1]) if "--build" in args else None
out = pathlib.Path(args[0] if args and not args[0].startswith("--") else "ios-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0
R, G, B = (230, 40, 40), (40, 200, 60), (40, 90, 230)



def open_more(pg):
    """T1030: click '#moreOpts summary' only when the disclosure is closed (a second click would close it again;
    Playwright cannot click a control inside a closed <details>)."""
    if pg.locator("#moreOpts").count() and not pg.evaluate("document.getElementById('moreOpts').open"):
        pg.click("#moreOpts summary")

def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra)[:300] + "]") if extra else ""), flush=True)


def png(rgb):
    b = io.BytesIO(); Image.new("RGB", (800, 600), rgb).save(b, "PNG"); return b.getvalue()


def make_pdf(pages):
    """A small valid PDF, each page filled with its colour (as test_pdf_pw.py)."""
    objs, n = {}, len(pages)
    ids = [4 + 2 * i for i in range(n)]
    objs[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[2] = b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % p for p in ids) + b"] /Count %d >>" % n
    objs[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    for i, (rgb, text) in enumerate(pages):
        pid = ids[i]
        objs[pid] = (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >>"
                     b" /Contents %d 0 R >>" % (pid + 1))
        c = (b"%.3f %.3f %.3f rg 0 0 612 792 re f 0 0 0 rg BT /F1 64 Tf 90 380 Td (%s) Tj ET"
             % (rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, text.encode()))
        objs[pid + 1] = b"<< /Length %d >>\nstream\n" % len(c) + c + b"\nendstream"
    body, offs = b"%PDF-1.7\n", {}
    for k in sorted(objs):
        offs[k] = len(body); body += b"%d 0 obj\n" % k + objs[k] + b"\nendobj\n"
    xref, total = len(body), max(objs) + 1
    body += b"xref\n0 %d\n0000000000 65535 f \n" % total + b"".join(b"%010d 00000 n \n" % offs[k] for k in range(1, total))
    return body + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (total, xref)


def media_file(kind):
    """A 4 s H.264/AAC MP4 or an MP3 made with ffmpeg (on PATH)."""
    p = out / ("t." + kind)
    if not p.exists():
        src = ["-f", "lavfi", "-i", "color=c=0x28C83C:s=320x240:d=4,format=yuv420p"] if kind == "mp4" else []
        enc = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"] if kind == "mp4" else []
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *src, "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
                        *enc, str(p)], check=True)
    return p.read_bytes()


TWO = make_pdf([(R, "PAGE ONE"), (B, "PAGE TWO")])
DIAG = """(() => { window.__diag = []; const add = s => window.__diag.push(String(s).slice(0, 200));
 document.addEventListener('securitypolicyviolation', e => add('CSP ' + e.violatedDirective + ' ' + e.blockedURI + ' from ' + (e.sourceFile || '?') + ':' + e.lineNumber));
 window.addEventListener('unhandledrejection', e => add('REJECTION ' + (e.reason && e.reason.message || e.reason)));
 const L = HTMLMediaElement.prototype.load, P = HTMLMediaElement.prototype.play; window.__plays = [];
 HTMLMediaElement.prototype.load = function () { if (navigator.userActivation && navigator.userActivation.isActive) this.__tap = true;
   return L.call(this); };
 HTMLMediaElement.prototype.play = function () { window.__plays.push({tag: this.tagName, tapUnlocked: !!this.__tap,
   active: !!(navigator.userActivation && navigator.userActivation.isActive)}); return P.call(this); };
})();"""
OLD = ("delete Map.prototype.getOrInsertComputed; delete Map.prototype.getOrInsert; "
       "delete WeakMap.prototype.getOrInsertComputed; delete WeakMap.prototype.getOrInsert; "
       "delete Math.sumPrecise; delete Promise.try;\n")
GEOM = ("Object.defineProperty(window, 'outerHeight', {get: () => window.innerHeight + 250});"
        "Object.defineProperty(window, 'outerWidth', {get: () => window.innerWidth + 200});")
TOUCH = """([type, id]) => { const s = document.getElementById('stage'); const r = s.getBoundingClientRect();
  s.dispatchEvent(new PointerEvent(type, {pointerId: id, pointerType: 'touch', isPrimary: id === 1, bubbles: true,
    cancelable: true, clientX: r.width / 2, clientY: r.height / 2, button: 0, buttons: type === 'pointerup' ? 0 : 1})); }"""

tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "%d:127.0.0.1:%d" % (PORT, PORT), NUC])
time.sleep(3)
errors = []
try:
    with sync_playwright() as pw:
        cb = pw.chromium.launch(channel="chrome", headless=True)
        jc = cb.new_context(viewport={"width": 1000, "height": 900}, extra_http_headers={"X-Auth-Email": ADMIN})
        jp = jc.new_page()
        jp.on("dialog", lambda d: d.accept())

        def make(files, label="Pat", pin="", shareable=False, zipit=False, hold=True):
            jp.goto(AB + "/new")
            jp.set_input_files("#file", files=[{"name": n, "mimeType": m, "buffer": d} for n, m, d in files])
            if shareable:
                jp.click("#linkType button:has-text('Shareable')")
                if zipit:
                    jp.click("#zipBtn")
            else:
                open_more(jp); jp.click("#partSecs button:has-text('3 s')")
                if not hold:
                    jp.uncheck("#holdView")
            jp.fill("#to", label)
            if pin:
                jp.fill("#pin", pin)
            jp.click("#go")
            jp.wait_for_selector("#done:not(.hidden)", timeout=60000)
            return jp.input_value("#out")

        def reasons(link):
            oid = link.split("/v/")[1][:6]
            r = next((x for x in jp.request.get(AB + "/api/items").json()["items"] if x["id"] == oid), None) or {}
            return r.get("burn_reasons") or ([r["burn_reason"]] if r.get("burn_reason") else [])

        wk = pw.webkit.launch()
        dev = pw.devices["iPhone 15"]

        def phone(old=False, geom=True, modern=False):
            """A fresh iPhone 15 (WebKit). old = an engine without the Safari-26.2-only built-ins (page and worker);
            geom = Safari's outer/inner size gap; modern = serve the OLD pdf.js modern build (the control)."""
            c = wk.new_context(**dev, accept_downloads=True)
            c.add_init_script((OLD if old else "") + (GEOM if geom else "") + DIAG)

            def worker(route):
                r = route.fetch()
                body = (MODERN / "pdf.worker.min.mjs").read_text(encoding="utf-8") if modern else r.text()
                route.fulfill(response=r, body=(OLD if old else "") + body)
            if old or modern:
                c.route("**/static/pdfworker.js", worker)
            if modern:
                c.route("**/static/pdfjs.js", lambda route: route.fulfill(response=route.fetch(),
                        body=(MODERN / "pdf.min.mjs").read_text(encoding="utf-8")))
            p = c.new_page()
            p.on("pageerror", lambda e: errors.append(str(e)[:200]))
            p.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" and "stylesheet" not in m.text
                 and "status of 410" not in m.text else None)
            return c, p

        def close(c, p):
            d = p.evaluate("window.__diag || []") if not p.is_closed() else []
            # page.screenshot() in Playwright WebKit injects its own <style> (no source file): measured 11-24, not ours.
            errors.extend(x for x in d if not x.startswith("CSP style-src-elem inline from ?:"))
            c.unroute_all(behavior="ignoreErrors")
            c.close()

        def opened(p, link, pin=""):
            p.goto(link)
            p.wait_for_selector("#pinBox:not(.hidden), #open:not(.hidden), #gate:not(.hidden)", timeout=20000)
            gate = p.is_visible("#gate")
            if pin:
                p.fill("#pin", pin); p.tap("#unlock")
            elif not gate:
                p.tap("#open")
            return gate

        def stage_up(p):
            p.wait_for_selector("#stage:not(.hidden)", timeout=30000)
            p.wait_for_timeout(1800)                   # past the start grace

        def colour_share(p, rgb):
            im = Image.open(io.BytesIO(p.screenshot())).convert("RGB").resize((98, 165))
            px = list(im.getdata())
            return sum(1 for q in px if all(abs(a - b) < 70 for a, b in zip(q, rgb))) / len(px)

        # ------------------------------------------------ 1. one-time photo, no PIN: gate, geometry, hold, Done
        link = make([("p.png", "image/png", png(R))])
        c, p = phone()
        gate = opened(p, link)
        check("iPhone: no private-tab gate, straight to View once", not gate and p.is_visible("#holdNote"))
        stage_up(p)
        p.wait_for_timeout(1500)
        check("iPhone sizes (outer = inner + bars): the view is NOT burned before the hold (was 'devtools')",
              not reasons(link) and "Gone" not in (p.text_content("body") or ""), reasons(link))
        p.evaluate(TOUCH, ["pointerdown", 1]); p.wait_for_timeout(1200)
        check("touch hold: the photo shows", colour_share(p, R) > 0.2)
        p.screenshot(path=str(out / "1-photo-hold.png"))
        p.wait_for_timeout(3000)
        check("touch hold: ends quietly after its 3 s (Done.)", (p.text_content("#void") or "") == "Done." if p.query_selector("#void") else False)
        check("touch hold: no burn reason", not reasons(link), reasons(link))
        close(c, p)

        # ------------------------------------------------ 2. lift early burns; PIN box 16px+
        link = make([("p.png", "image/png", png(G))], pin="482913")
        c, p = phone()
        p.goto(link); p.wait_for_selector("#pinBox:not(.hidden)")
        fs = p.evaluate("parseFloat(getComputedStyle(document.getElementById('pin')).fontSize)")
        check("PIN box font >= 16px (iOS does not zoom in on it)", fs >= 16, fs)
        p.fill("#pin", "482913"); p.tap("#unlock"); stage_up(p)
        p.evaluate(TOUCH, ["pointerdown", 1]); p.wait_for_timeout(1000)
        check("PIN link opens and the held photo shows", colour_share(p, G) > 0.2)
        p.evaluate(TOUCH, ["pointerup", 1]); p.wait_for_timeout(800)
        check("lifting the finger early burns it (reason lifted) with the Gone screen",
              reasons(link) == ["lifted"] and p.evaluate("!document.querySelector('#stage canvas')"), reasons(link))
        close(c, p)

        # ------------------------------------------------ 3. PDFs on an 'iOS 18' engine
        link = make([("t.pdf", "application/pdf", TWO)])
        c, p = phone(old=True)
        opened(p, link); stage_up(p); p.evaluate(TOUCH, ["pointerdown", 1])
        ok = False
        for _ in range(40):
            if p.evaluate("window.__abyssPage") == 1:
                ok = True; break
            p.wait_for_timeout(250)
        p.wait_for_timeout(500)
        cs = colour_share(p, R)
        check("one-time PDF on an iOS-18-like engine: page 1 drawn", ok and cs > 0.2, cs)
        p.screenshot(path=str(out / "3-pdf-ios18.png"))
        p.wait_for_timeout(3300)
        check("... then page 2 by itself", p.evaluate("window.__abyssPage") == 2 and colour_share(p, B) > 0.2)
        close(c, p)
        share_pdf = make([("s.pdf", "application/pdf", TWO)], label="Sam", shareable=True)
        c, p = phone(old=True)
        opened(p, share_pdf); p.wait_for_timeout(5000)
        check("shareable PDF on an iOS-18-like engine: both pages drawn",
              p.evaluate("window.__abyssDrawn") == 2 and p.locator(".pdf-page canvas").count() == 2, p.evaluate("window.__abyssDrawn"))
        close(c, p)
        if MODERN:
            c, p = phone(old=True, modern=True)
            opened(p, share_pdf); p.wait_for_timeout(5000)
            check("CONTROL: the old modern pdf.js build draws NOTHING on that engine (the bug Jason saw)",
                  not p.evaluate("window.__abyssDrawn"), p.evaluate("window.__abyssDrawn"))
            close(c, p)
            errors[:] = [e for e in errors if "getOrInsert" not in e and "Promise.try" not in e]

        # ------------------------------------------------ 4. video and sound: the playing element was unlocked by the tap
        for kind, mime, label in (("mp4", "video/mp4", "video"), ("mp3", "audio/mpeg", "sound"), ("m4a", "audio/mp4", "sound m4a")):
            data = media_file("mp4" if kind == "mp4" else "mp3") if kind != "m4a" else None
            if kind == "m4a":
                p4 = out / "t.m4a"
                if not p4.exists():
                    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
                                    "-c:a", "aac", str(p4)], check=True)
                data = p4.read_bytes()
            for hold in (True, False):
                link = make([("t." + kind, mime, data)], hold=hold)
                c, p = phone()
                opened(p, link); stage_up(p)
                if hold:
                    p.evaluate(TOUCH, ["pointerdown", 1])
                p.wait_for_timeout(1000)
                plays = p.evaluate("window.__plays")
                tag = "VIDEO" if kind == "mp4" else "AUDIO"
                check("%s (hold %s): play() runs on the %s that the View once tap unlocked (load() in the tap)"
                      % (label, "on" if hold else "off", tag.lower()), plays and all(x["tag"] == tag and x["tapUnlocked"] for x in plays), plays)
                if kind == "mp4":
                    a = p.evaluate("(() => { const v = document.querySelector('video'); return v ? [v.playsInline, v.hasAttribute('playsinline'), v.muted] : null; })()")
                    check("video: playsinline, not muted", a in ([True, True, False], None), a)
                close(c, p)

        # ------------------------------------------------ 5. shareable photo / video, zip with contents list
        for name, mime, data, rgb in (("s.png", "image/png", png(B), B), ("s.mp4", "video/mp4", media_file("mp4"), None)):
            link = make([(name, mime, data)], label="Sam", shareable=True)
            c, p = phone()
            opened(p, link); p.wait_for_timeout(3000)
            if rgb:
                check("shareable photo shows", p.evaluate("(() => { const i = document.querySelector('#shared img'); return i && i.naturalWidth; })()") == 800)
            else:
                v = p.evaluate("(() => { const v = document.querySelector('#shared video'); return v && [v.controls, v.playsInline, v.src.startsWith('blob:')]; })()")
                check("shareable video: a video with controls, playsinline, blob: source", v == [True, True, True], v)
            check("shareable: Download offered", p.is_visible("#dl"))
            close(c, p)
        link = make([("a.png", "image/png", png(B)), ("b.pdf", "application/pdf", TWO)], label="Zed", shareable=True, zipit=True)
        c, p = phone(old=True)
        opened(p, link)
        p.wait_for_selector(".zipls", timeout=30000)
        names = p.eval_on_selector_all(".zrow .ztx b", "els => els.map(e => e.textContent)")
        check("zip link: contents list of both files", names == ["a.png", "b.pdf"], names)
        p.tap(".zrow:has-text('b.pdf') button:has-text('Preview')")
        ok = False
        for _ in range(40):
            if p.query_selector(".zprev .pdf-page canvas"):
                ok = True; break
            p.wait_for_timeout(250)
        check("zip link: PDF preview drawn (iOS-18-like engine)", ok)
        p.screenshot(path=str(out / "5-zip.png"), full_page=True)
        close(c, p)

        # ------------------------------------------------ 6. album link (aview): sizes, hold, Done
        jp.goto(AB + "/album/")
        jp.wait_for_selector("#homeMsg")
        if not jp.eval_on_selector("#newBox", "e => e.open"):  # T1027: opens itself on an empty list
            jp.click("#newBox summary")
        jp.fill("#newName", "iPhone test"); jp.click("#create")
        jp.wait_for_selector("#recover:not(.hidden)"); jp.click("#recDone")
        jp.wait_for_selector("#openBox:not(.hidden)")
        if jp.is_checked("#trimFirst"):
            jp.uncheck("#trimFirst")
        jp.click("summary:has-text('How it plays')")
        jp.click("#sSecs button:has-text('3 s')")
        if not jp.is_checked("#sHold"):
            jp.check("#sHold")
        jp.set_input_files("#file", files=[{"name": "a.png", "mimeType": "image/png", "buffer": png(R)},
                                           {"name": "b.pdf", "mimeType": "application/pdf", "buffer": TWO}])
        for _ in range(120):
            if jp.locator("#sheet li").count() == 2:
                break
            jp.wait_for_timeout(250)
        jp.fill("#glabel", "Ana"); jp.click("#gmake")
        jp.wait_for_selector("#gout:not(.hidden)", timeout=30000)
        alink = jp.input_value("#gurl")
        check("album link made", "#k=" in alink, alink[:50])
        c, p = phone(old=True)
        gate = opened(p, alink)
        check("album link on iPhone: no gate", not gate)
        stage_up(p); p.wait_for_timeout(1200)
        check("album link: not burned before the hold (iPhone sizes)", "Gone" not in (p.text_content("body") or "")
              and "Ended" not in (p.text_content("body") or ""))
        p.evaluate(TOUCH, ["pointerdown", 1]); p.wait_for_timeout(1200)
        check("album link: touch hold shows the photo", colour_share(p, R) > 0.2)
        ok = False
        for _ in range(40):
            if p.evaluate("window.__abyssPage") == 1:
                ok = True; break
            p.wait_for_timeout(250)
        check("album link: then the PDF page (iOS-18-like engine)", ok)
        p.screenshot(path=str(out / "6-album.png"))
        p.wait_for_timeout(7500)
        check("album link: ends quietly (Done.)", "Done." in (p.text_content("body") or ""), (p.text_content("body") or "")[:80])
        close(c, p)
        wk.close(); cb.close()
finally:
    tunnel.terminate()

check("no page errors, CSP violations or unhandled rejections", not errors, sorted(set(errors))[:6])
print("ALL PASS" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
