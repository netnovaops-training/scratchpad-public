#!/usr/bin/env python3
"""test_pdf_pw.py - Abyss PDF viewing (PDF.js) in real Chrome (Playwright), 2026-11-24. Runs on the PC against the
SANDBOX (compose project abysspdf-sb on the NUC), through the sandbox Caddy that adds the proxy secret:

    ssh server@100.64.0.10 bash ~/sandbox/abyss-pdf/pdf-sb.sh up
    python test_pdf_pw.py OUT_DIR            (opens its own ssh tunnel for 18344)

PDFs are written here by hand (no library): page 1 filled red with "PAGE ONE", page 2 blue with "PAGE TWO", and a
third PDF whose OpenAction, Names/JavaScript and page-open action are JavaScript (app.alert, console.println,
submitForm to http://127.0.0.1:9/pwned). Links are made on /new like Jason does (file input, Pat, PIN).
Checks: a one-time PDF link with a PIN opens; holding draws page 1 (red) then page 2 (blue), each with the watermark
in its pixels, then ends quietly ("Done.", 410); the stage holds only canvases (no text layer, no embed/iframe); the
worker and every request come from the Abyss origin; no CSP violation; blur burns (big watermark screen, 410, reason
blur), beforeprint burns (reason print); the JavaScript PDF renders but no dialog, no console line, no request;
a shareable PDF link draws its pages lazily and Download is the original byte for byte; no page errors.
Prints PASS/FAIL; exit 1 if any fail. Screenshots in OUT_DIR.
"""
import io
import pathlib
import subprocess
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://127.0.0.1:18344"
ADMIN = "pw@example.test"
RED, BLUE, GREEN = (220, 40, 40), (40, 80, 220), (40, 170, 70)
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "pdf-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0



def open_more(pg):
    """T1030: click '#moreOpts summary' only when the disclosure is closed (a second click would close it again;
    Playwright cannot click a control inside a closed <details>)."""
    if pg.locator("#moreOpts").count() and not pg.evaluate("document.getElementById('moreOpts').open"):
        pg.click("#moreOpts summary")

def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra else ""), flush=True)


def wait_until(fn, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(0.2)
    return False


def make_pdf(pages, js=None):
    """A small valid PDF: each page (rgb, text) filled with its colour, the text in Helvetica. js: a JavaScript
    action used as the document OpenAction, in the Names/JavaScript tree and as each page's open action."""
    objs = {}
    n = len(pages)
    page_ids = [4 + 2 * i for i in range(n)]
    js_id = 4 + 2 * n
    cat = b"<< /Type /Catalog /Pages 2 0 R"
    if js:
        cat += b" /OpenAction %d 0 R /Names << /JavaScript << /Names [(pw) %d 0 R] >> >>" % (js_id, js_id)
    objs[1] = cat + b" >>"
    objs[2] = b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % p for p in page_ids) + b"] /Count %d >>" % n
    objs[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    for i, (rgb, text) in enumerate(pages):
        pid = page_ids[i]
        aa = b" /AA << /O %d 0 R >>" % js_id if js else b""
        objs[pid] = (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >>"
                     b" /Contents %d 0 R%s >>" % (pid + 1, aa))
        c = (b"%.3f %.3f %.3f rg 0 0 612 792 re f 0 0 0 rg BT /F1 64 Tf 90 380 Td (%s) Tj ET"
             % (rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, text.encode()))
        objs[pid + 1] = b"<< /Length %d >>\nstream\n" % len(c) + c + b"\nendstream"
    if js:
        objs[js_id] = b"<< /S /JavaScript /JS (" + js.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode() + b") >>"
    body = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"
    offs = {}
    for k in sorted(objs):
        offs[k] = len(body)
        body += b"%d 0 obj\n" % k + objs[k] + b"\nendobj\n"
    xref = len(body)
    total = max(objs) + 1
    body += b"xref\n0 %d\n0000000000 65535 f \n" % total
    for k in range(1, total):
        body += b"%010d 00000 n \n" % offs[k]
    body += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (total, xref)
    return body


def stats(png, colour):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    im = im.resize((im.width // 4, im.height // 4))
    px = list(im.get_flattened_data()) if hasattr(im, 'get_flattened_data') else list(im.getdata())
    n = len(px)
    mark = sum(1 for r, g, b in px if (r > 170 and g > 170 and b > 170) or (r > 200 and 90 < g < 170 and b < 100)) / n
    orange = sum(1 for r, g, b in px if r > 200 and 90 < g < 170 and b < 100) / n
    col = sum(1 for p in px if all(abs(a - b) < 60 for a, b in zip(p, colour))) / n
    return {"mark": round(mark, 4), "orange": round(orange, 4), "colour": round(col, 3)}


# The page canvas's OWN pixels (not the overlay): the share of pixels the watermark lightened. The test pages have
# one channel at 40 (+/- the 40 flicker noise, so at most 80 without a stamp); the stamp (white at 30%) lifts every
# channel above 95. Its thin letters cover about 1-2% of the page (measured 1.4% red, 2.2% blue): > 0.5% = stamped.
PIXEL_MARK_JS = """() => { const c = document.querySelector('#stage canvas.media'); if (!c || !c.width) return -1;
  const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let k = 0;
  for (let i = 0; i < d.length; i += 4) if (Math.min(d[i], d[i + 1], d[i + 2]) > 95) k++;
  return k / (d.length / 4); }"""


TWO = make_pdf([(RED, "PAGE ONE"), (BLUE, "PAGE TWO")])
JSPDF = make_pdf([(GREEN, "SCRIPT PDF")], js="app.alert('PDFJS-PWNED'); console.println('PDFJS-PWNED'); "
                 "this.submitForm('http://127.0.0.1:9/pwned'); app.launchURL('http://127.0.0.1:9/pwned2', true);")
SHARE = make_pdf([(RED, "SHARE ONE"), (BLUE, "SHARE TWO")]) + b"%PW-PDF-ORIGINAL\n"

tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18344:127.0.0.1:18344", NUC])
time.sleep(3)
errors, csp, dialogs, pwned_console, foreign = [], [], [], [], []
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])

        def watch_page(pg):
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("console", lambda m: (csp.append(m.text) if "Content Security Policy" in m.text else None,
                                        pwned_console.append(m.text) if "PWNED" in m.text else None))
            pg.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
            pg.on("request", lambda r: foreign.append(r.url) if not r.url.startswith((AB + "/", "blob:", "data:")) else None)

        def ctx(admin):
            c = b.new_context(viewport={"width": 1000, "height": 900}, color_scheme="dark", accept_downloads=True,
                              extra_http_headers={"X-Auth-Email": ADMIN} if admin else {})
            c.on("page", watch_page)
            return c

        jc = ctx(True)
        jp = jc.new_page()

        def make_link(data, name, label, pin="", shareable=False):
            jp.goto(AB + "/new")
            jp.set_input_files("#file", files=[{"name": name, "mimeType": "application/pdf", "buffer": data}])
            if shareable:
                jp.click("#linkType button:has-text('Shareable')")
            else:
                open_more(jp); jp.click("#partSecs button:has-text('3 s')")
            jp.fill("#to", label)
            if pin:
                jp.fill("#pin", pin)
            jp.click("#go")
            jp.wait_for_selector("#done:not(.hidden)", timeout=60000)
            return jp.input_value("#out")

        def reasons(oid):
            rows = jp.request.get(AB + "/api/items").json()["items"]
            r = next((x for x in rows if x["id"] == oid[:6]), None) or {}
            return r.get("burn_reasons") or ([r["burn_reason"]] if r.get("burn_reason") else [])

        def open_hold(link, pin=""):
            """Recipient: open the link (PIN if any), then press and hold in the middle. Returns (page, item id)."""
            p = rc.new_page()
            p.goto(link)
            if pin:
                p.wait_for_selector("#pinBox:not(.hidden)", timeout=15000)
                p.fill("#pin", pin)
                p.click("#unlock")
            else:
                p.wait_for_selector("#open:not(.hidden)", timeout=15000)
                p.click("#open")
            p.wait_for_selector("#stage:not(.hidden)", timeout=30000)
            time.sleep(1.8)                       # past the start grace and the key-then-hold rule
            vp = p.viewport_size
            p.mouse.move(vp["width"] / 2, vp["height"] / 2)
            p.mouse.down()
            return p, link.split("/v/")[1].split("#")[0]

        rc = ctx(False)
        # ---------------------------------------------------------------- one-time PDF with a PIN: page 1, page 2, Done
        jp.goto(AB + "/new")
        check("/new says photos AND PDF pages show for the chosen time",
              "Each photo or PDF page shows for" in jp.text_content("#partLabel"))
        link = make_link(TWO, "two pages.pdf", "Pat", pin="482913")
        check("a one-time PDF link with a PIN is made", "/v/" in link and "#k=" in link, link[:40])
        p, oid = open_hold(link, pin="482913")
        check("page 1 is drawn", wait_until(lambda: p.evaluate("window.__abyssPage") == 1, 30))
        check("the PDF has 2 pages", p.evaluate("window.__abyssPages") == 2, p.evaluate("window.__abyssPages"))
        time.sleep(0.6)
        s1 = p.screenshot(path=str(out / "01-page1.png"))
        st1 = stats(s1, RED)
        pm1 = p.evaluate(PIXEL_MARK_JS)
        check("page 1 on screen (red), the watermark drawn into its pixels", st1["colour"] > 0.25 and pm1 > 0.005, (st1, pm1))
        dom = p.evaluate("""() => ({tags: [...document.querySelectorAll('#stage *')].map(e => e.tagName),
          bad: document.querySelectorAll('embed, iframe, object, .textLayer, .annotationLayer, #stage span').length,
          sel: String(getSelection())})""")
        check("the stage holds only canvases: no text layer, no embed/iframe/object", dom["tags"] == ["CANVAS"]
              and dom["bad"] == 0 and dom["sel"] == "", dom)
        check("page 2 follows by itself (forward only)", wait_until(lambda: p.evaluate("window.__abyssPage") == 2, 10))
        time.sleep(0.6)
        s2 = p.screenshot(path=str(out / "02-page2.png"))
        st2 = stats(s2, BLUE)
        pm2 = p.evaluate(PIXEL_MARK_JS)
        check("page 2 on screen (blue), the watermark drawn into its pixels", st2["colour"] > 0.25 and pm2 > 0.005, (st2, pm2))
        check("after the last page it ends quietly (Done.)",
              wait_until(lambda: "Done." in (p.text_content("#void") or ""), 15))
        p.mouse.up()
        check("the one-time PDF link is gone after its view (410)", rc.request.get(AB + "/api/items/" + oid).status == 410)
        p.close()

        # ---------------------------------------------------------------- capture hints burn
        for hint, ev in (("blur", "window.dispatchEvent(new Event('blur'))"),
                         ("print", "window.dispatchEvent(new Event('beforeprint'))")):
            l2 = make_link(TWO, "hint %s.pdf" % hint, "Hint " + hint)
            p, oid = open_hold(l2)
            wait_until(lambda: p.evaluate("window.__abyssPage") == 1, 30)
            time.sleep(0.4)
            p.evaluate(ev)
            time.sleep(0.6)
            sb = p.screenshot(path=str(out / ("03-burn-%s.png" % hint)))
            stb = stats(sb, RED)
            check("%s during a PDF view burns: the big watermark screen, no page left" % hint,
                  stb["orange"] > 0.002 and stb["colour"] < 0.02 and p.evaluate("document.querySelectorAll('#stage canvas').length") == 0, stb)
            p.mouse.up()
            check("%s: the item is gone (410) and the sender sees reason %s" % (hint, hint),
                  rc.request.get(AB + "/api/items/" + oid).status == 410 and wait_until(lambda: hint in reasons(oid), 10),
                  reasons(oid))
            p.close()

        # ---------------------------------------------------------------- a PDF with JavaScript: drawn, never run
        l3 = make_link(JSPDF, "script.pdf", "Script")
        p, oid = open_hold(l3)
        check("the JavaScript PDF is drawn", wait_until(lambda: p.evaluate("window.__abyssPage") == 1, 30))
        time.sleep(1.5)
        st3 = stats(p.screenshot(path=str(out / "04-script-pdf.png")), GREEN)
        check("the JavaScript PDF's page is on screen", st3["colour"] > 0.25, st3)
        check("its JavaScript did not run: no dialog, no console line, no request out",
              not dialogs and not pwned_console and not any("pwned" in u for u in foreign), (dialogs, pwned_console, foreign))
        p.mouse.up()
        p.close()

        # ---------------------------------------------------------------- shareable PDF: pages + Download
        ls = make_link(SHARE, "shared doc.pdf", "Ana", shareable=True)
        check("a shareable PDF link is made", "/a/" in ls, ls[:40])
        p = rc.new_page()
        p.goto(ls)
        p.click("#open")
        p.wait_for_selector("#shared .pdf-page canvas", timeout=30000)
        check("the shareable link draws its pages (2) as canvases",
              p.evaluate("window.__abyssPages") == 2 and wait_until(lambda: p.evaluate("window.__abyssDrawn") >= 1, 10))
        p.evaluate("document.querySelector('.pdf-pages').scrollTop = 1e6")
        check("page 2 is drawn when scrolled to", wait_until(lambda: p.evaluate("window.__abyssDrawn") == 2, 10))
        p.screenshot(path=str(out / "05-shareable.png"), full_page=True)
        with p.expect_download() as dl:
            p.click("#dl")
        d = dl.value
        check("the shareable PDF still downloads: the original byte for byte, its name kept",
              open(d.path(), "rb").read() == SHARE and d.suggested_filename == "shared doc.pdf", d.suggested_filename)
        p.close()

        # ---------------------------------------------------------------- origin, CSP, errors
        check("every request stays on the Abyss origin (the worker included, no CDN)", not foreign, foreign[:5])
        check("no CSP violation", not csp, csp[:3])
        check("no page errors", not errors, errors[:3])
        b.close()
finally:
    tunnel.terminate()
print("ALL PASS" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
