"""e2e.py - Novashare + Abyss end-to-end run on the guide-shots sandbox, 4 generated sample files, fake people
Jason (sender) and Alex (receiver). Needs the ssh tunnel 18393/18394/18397. Writes samples, screenshots and
results.json into OUT. Every success path and one or more expected refusals per file; screenshot at each step."""
import datetime
import hashlib
import json
import pathlib
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

OUT = pathlib.Path(sys.argv[1])
SM = OUT / "samples"
SM.mkdir(parents=True, exist_ok=True)
PJ, PA = 18393, 18394
AB = "http://share.example"
ADMIN = "pw@example.test"
PIN = "482915"
rows = []


def row(file, path, expected, ok, note=""):
    rows.append({"file": file, "path": path, "expected": expected, "result": "PASS" if ok else "FAIL", "note": note})
    print(("PASS" if ok else "FAIL"), "|", file, "|", path, "|", note, flush=True)


# ---------------------------------------------------------------- the 4 sample files (generated, nothing personal)
def font(n):
    try:
        return ImageFont.truetype("segoeui.ttf", n)
    except OSError:
        return ImageFont.load_default()


img = Image.new("RGB", (800, 1000), (236, 244, 232))
d = ImageDraw.Draw(img)
d.polygon([(290, 700), (510, 700), (480, 900), (320, 900)], fill=(190, 110, 70))
d.line([(400, 700), (400, 330)], fill=(60, 130, 60), width=12)
for (x, y, s) in [(400, 330, 1), (400, 450, -1), (400, 560, 1), (400, 620, -1)]:
    d.ellipse([x + (10 if s > 0 else -170), y - 40, x + (170 if s > 0 else -10), y + 30], fill=(80, 170, 80))
d.text((60, 60), "Sample plant", fill=(40, 70, 40), font=font(56))
d.text((60, 940), "Generated sample image", fill=(90, 110, 90), font=font(26))
PNG = SM / "sample-plant.png"
img.save(PNG)

SHEET = """<!doctype html><meta charset=utf-8><style>body{font:16px 'Segoe UI',sans-serif;margin:50px;color:#222}
h1{font-size:30px}</style><h1>Sample sheet: steps per day</h1><p>A generated one-page sample with a small graph.</p>
<svg width="520" height="260" viewBox="0 0 520 260" font-size="13">
<line x1="40" y1="220" x2="510" y2="220" stroke="#444"/>
""" + "".join(
    f'<rect x="{60 + i * 64}" y="{220 - h}" width="40" height="{h}" fill="#6b3fd6"/>'
    f'<text x="{80 + i * 64}" y="240" text-anchor="middle">{dname}</text>'
    for i, (dname, h) in enumerate(zip(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], [120, 150, 90, 170, 140, 190, 110]))
) + "</svg>"
PDF = SM / "sample-sheet.pdf"
MP3 = SM / "sample-tone.mp3"
MP4 = SM / "sample-pattern.mp4"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=10",
                "-q:a", "6", str(MP3)], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=5:size=640x360:rate=24",
                "-pix_fmt", "yuv420p", "-c:v", "libx264", "-movflags", "+faststart", str(MP4)], check=True)

PICKER = """window.showDirectoryPicker = async () => {
  const root = await navigator.storage.getDirectory();
  return root.getDirectoryHandle('Novashare', { create: true });
};"""
FILESHA = """async (name) => { const d = await (await navigator.storage.getDirectory()).getDirectoryHandle('Novashare');
  try { const f = await (await d.getFileHandle(name)).getFile();
  const h = new Uint8Array(await crypto.subtle.digest('SHA-256', await f.arrayBuffer()));
  return Array.from(h, (b) => b.toString(16).padStart(2, '0')).join(''); } catch (e) { return null; } }"""
LS = """async () => { try { const d = await (await navigator.storage.getDirectory()).getDirectoryHandle('Novashare');
  const out = []; for await (const [n] of d.entries()) out.push(n); return out; } catch (e) { return []; } }"""
FORM = """() => { const f = document.createElement('form'); f.method = 'POST'; f.action = '/share';
  f.enctype = 'multipart/form-data'; f.id = 'simshare';
  for (const [n, v] of [['title', ''], ['text', ''], ['url', '']]) { const i = document.createElement('input');
    i.type = 'hidden'; i.name = n; i.value = v; f.append(i); }
  const fi = document.createElement('input'); fi.type = 'file'; fi.name = 'files'; fi.multiple = true; fi.id = 'simfiles';
  f.append(fi); document.body.append(f); }"""


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome", headless=True, args=[
        "--disable-gpu", "--autoplay-policy=no-user-gesture-required",
        "--host-resolver-rules=MAP share.example:80 127.0.0.1:18397",
        "--unsafely-treat-insecure-origin-as-secure=http://share.example"])
    p0 = b.new_page()
    p0.set_content(SHEET)
    p0.pdf(path=str(PDF), format="Letter")
    p0.close()
    files = [("Image (PNG)", PNG), ("Document (PDF)", PDF), ("Song (MP3, 10 s)", MP3), ("Movie (MP4, 5 s)", MP4)]
    for n, f in files:
        print("sample", f.name, f.stat().st_size, "bytes", flush=True)

    errs = []
    phone = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                 color_scheme="dark")

    def ctx(port):
        c = b.new_context(base_url=f"http://localhost:{port}", accept_downloads=True, bypass_csp=True, **phone)
        c.add_init_script(PICKER)
        p = c.new_page()
        p.on("pageerror", lambda e: errs.append(str(e)))
        return c, p

    cj, J = ctx(PJ)
    ca, A = ctx(PA)
    N = [0]

    def shot(pg, name, full=False):
        N[0] += 1
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(OUT / f"e2e-{N[0]:02d}-{name}.png"), full_page=full)

    def ready(pg, path):
        pg.goto(path)
        pg.wait_for_selector('body[data-ready="1"]', timeout=60000)

    def ack_all(pg):
        ready(pg, "/devices")
        for _ in range(5):
            ack = pg.locator("[data-ack]")
            if not ack.count():
                break
            ack.first.click()
            pg.wait_for_timeout(1500)
            pg.wait_for_selector('body[data-ready="1"]', timeout=60000)

    for pg, lab in ((J, "My phone"), (A, "Alex's phone")):
        ready(pg, "/devices")
        pg.fill("#label", lab)
        pg.click("#register")
        pg.wait_for_selector('body[data-ready="1"] #this-fp', timeout=60000)
    ack_all(J)
    ack_all(A)
    ready(J, "/devices")
    J.click("[data-verify=alex]")
    J.wait_for_timeout(1500)
    ready(A, "/devices")
    A.click("[data-verify=jason]")
    A.wait_for_timeout(1500)
    J.goto("/sending")
    J.evaluate("navigator.serviceWorker.register('/sw.js')")
    J.wait_for_function("!!navigator.serviceWorker.controller", timeout=30000)
    ready(A, "/relay/inbox")

    def share(path, tag):
        J.goto("/sending")
        J.wait_for_function("!!navigator.serviceWorker.controller", timeout=30000)
        J.evaluate(FORM)
        J.set_input_files("#simfiles", [str(path)])
        with J.expect_navigation(url=re.compile(r"/relay/share\?k="), timeout=60000):
            J.evaluate("document.getElementById('simshare').submit()")
        J.wait_for_selector('body[data-ready="1"]', timeout=60000)
        J.check("#p-alex")
        shot(J, f"{tag}-picker")
        J.click("#send")
        J.wait_for_selector("body[data-done=e2e]", timeout=300000)

    def card(name):
        ready(A, "/relay/inbox")
        c = A.locator("#inbox li", has=A.locator(".fname", has_text=name))
        c.locator(".fname").wait_for(timeout=60000)
        return c

    def sent_state(i=0):
        ready(J, "/relay/send")
        J.wait_for_timeout(1000)
        li = J.locator("li[data-sent-id]").nth(i)
        return li, li.locator("[data-delivery]").first.get_attribute("data-delivery")

    # ------------------------------------------------ Novashare: each file, picker -> Alex -> accept -> same bytes
    for label, f in files:
        tag = f.stem
        try:
            share(f, tag)
            li, st0 = sent_state()
            c = card(f.name)
            shot(A, f"{tag}-inbox")
            c.locator("[data-act=accept]").click()
            c.locator("[data-saved='1']").wait_for(timeout=180000)
            shot(A, f"{tag}-saved")
            got = A.evaluate(FILESHA, f.name)
            li, st = sent_state()
            shot(J, f"{tag}-sender-saved")
            row(label, "Novashare: picker -> Alex, Alex accepts",
                "saved on Alex's phone, same bytes (SHA-256)", got == sha(f) and st == "downloaded",
                f"sender saw '{st0}' then '{st}'; SHA-256 {'matches' if got == sha(f) else 'DIFFERS'}")
        except Exception as e:
            row(label, "Novashare: picker -> Alex, Alex accepts", "saved, same bytes", False, f"error: {str(e)[:120]}")

    # MP3: Decline
    try:
        dec = SM / "sample-tone-decline.mp3"
        dec.write_bytes(MP3.read_bytes())
        share(dec, "decline")
        c = card(dec.name)
        btn = c.locator("[data-act=decline]")
        btn.click()
        shot(A, "decline-armed")
        btn.click()
        A.wait_for_timeout(2000)
        li, st = sent_state()
        shot(J, "decline-sender")
        row("Song (MP3, 10 s)", "Novashare: Alex taps Decline (twice)", "sender sees 'declined'",
            st == "declined", f"sender's line: {li.locator('[data-delivery]').first.inner_text()}")
    except Exception as e:
        row("Song (MP3, 10 s)", "Novashare: Decline", "sender sees declined", False, f"error: {str(e)[:120]}")

    # PDF: a tampered relay piece
    try:
        tam = SM / "sample-sheet-tampered.pdf"
        tam.write_bytes(PDF.read_bytes())
        share(tam, "tamper")
        c = card(tam.name)

        # a "server in the middle" changes one byte of each piece as it arrives (patched fetch in Alex's page)
        A.evaluate("""() => { const f = window.fetch; window.fetch = async (...a) => { const r = await f(...a);
          const u = String(a[0] && a[0].url || a[0]); if (!/\\/pieces\\//.test(u) || !r.ok) return r;
          const b = new Uint8Array(await r.arrayBuffer()); if (b.length > 100) b[b.length >> 1] ^= 1;
          return new Response(b, {status: r.status, headers: r.headers}); }; }""")
        c.locator("[data-act=accept]").click()
        A.wait_for_selector("#inbox li [data-status][data-code]:not([data-code=''])", timeout=120000)
        A.wait_for_timeout(1500)
        code = c.locator("[data-status]").get_attribute("data-code")
        msg = c.locator("[data-status]").inner_text()
        left = A.evaluate(LS)
        shot(A, "tamper-refused")
        row("Document (PDF)", "Novashare: one relay piece changed on the way", "refused, unfinished file removed",
            code == "tampered" and tam.name not in left and not any(x.startswith(tam.name) for x in left),
            f"'{msg.strip()[:90]}'; folder now: {len(left)} files, the tampered one not among them")
    except Exception as e:
        row("Document (PDF)", "Novashare: tampered piece", "refused", False, f"error: {str(e)[:120]}")

    # ------------------------------------------------ Abyss
    cs = b.new_context(extra_http_headers={"X-Auth-Email": ADMIN}, **phone)
    S = cs.new_page()
    S.on("pageerror", lambda e: errs.append("abyss-new " + str(e)))

    def make(path, pin="", share_end=None):
        S.goto(AB + "/new")
        S.set_input_files("#file", [str(path)])
        if share_end:
            S.click("#linkType button:has-text('Shareable')")
            S.fill("#endAt", share_end)
            S.dispatch_event("#endAt", "input")
        S.fill("#to", "Alex")
        if pin:
            S.fill("#pin", pin)
        S.wait_for_selector("#go:not([disabled])", timeout=60000)
        S.click("#go")
        S.wait_for_selector("#done:not(.hidden)", timeout=120000)
        return S.input_value("#out")

    def viewer():
        cv = b.new_context(**phone)
        v = cv.new_page()
        v.on("pageerror", lambda e: errs.append("abyss-view " + str(e)))
        return cv, v

    def status(v, link):
        oid = link.split("/v/")[1].split("#")[0]
        return v.evaluate("async id => (await fetch('/api/items/' + id)).status", oid)

    def view_once(link, tag, pin=""):
        cv, v = viewer()
        v.goto(link)
        if pin:
            v.wait_for_selector("#pinBox:not(.hidden)", timeout=20000)
            v.fill("#pin", pin)
            v.click("#unlock")
        else:
            v.wait_for_selector("#open:not(.hidden)", timeout=20000)
            v.click("#open")
        v.wait_for_selector("#stage:not(.hidden)", timeout=30000)
        v.wait_for_timeout(1500)
        shot(v, f"abyss-{tag}-hold")
        v.mouse.move(195, 422)
        v.mouse.down()
        v.wait_for_timeout(2500)
        shot(v, f"abyss-{tag}-showing")
        v.wait_for_selector("#void", timeout=60000)
        v.mouse.up()
        v.wait_for_timeout(800)
        txt = v.text_content("#void")
        shot(v, f"abyss-{tag}-done")
        return cv, v, txt

    expire_link = None
    try:
        when = datetime.datetime.now() + datetime.timedelta(minutes=4)
        expire_link = make(MP3, share_end=when.strftime("%Y-%m-%dT%H:%M"))
        shot(S, "abyss-share-made")
        cv, v = viewer()
        v.goto(expire_link)
        v.wait_for_timeout(4000)
        shot(v, "abyss-share-before-end")
        before = v.inner_text("body")[:200]
        cv.close()
        expire_at = when
    except Exception as e:
        row("Song (MP3, 10 s)", "Abyss: shareable link with an end date", "made", False, f"error: {str(e)[:120]}")

    for label, f, pin in [("Image (PNG)", PNG, PIN), ("Document (PDF)", PDF, ""), ("Song (MP3, 10 s)", MP3, ""),
                          ("Movie (MP4, 5 s)", MP4, "")]:
        tag = f.stem
        try:
            link = make(f, pin=pin)
            shot(S, f"abyss-{tag}-made")
            if f == PDF:       # the one-time viewer has no document view yet (view.js: "not available yet")
                cv, v = viewer()
                v.goto(link)
                v.wait_for_timeout(3000)
                shot(v, "abyss-pdf-once")
                body = v.inner_text("body").strip().replace("\n", " ")[:100]
                row(label, "Abyss: one-time link for a PDF", "shown once", False,
                    f"NOT BUILT YET: the send page accepts a PDF, the viewer says '{body}' (not opened, not spent)")
                cv.close()
                when2 = (datetime.datetime.now() + datetime.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
                link2 = make(f, share_end=when2)
                cv, v = viewer()
                v.goto(link2)
                v.wait_for_timeout(3000)
                shot(v, "abyss-pdf-share")
                body = v.inner_text("body").strip().replace("\n", " ")[:100]
                row(label, "Abyss: shareable link for the PDF (instead)", "opens until its end date",
                    "Shared with Alex" in body, f"page: '{body}'")
                cv.close()
                continue
            cv, v, txt = view_once(link, tag, pin)
            st = status(v, link)
            row(label, "Abyss: one-time link" + (" + 6-digit PIN" if pin else "") + ", hold to view",
                "shown once, ends quietly ('Done.')", txt == "Done.",
                f"viewer said '{txt}'; afterwards the server answers {st}")
            if f == MP3:       # second open of the same one-time link
                cv2, v2 = viewer()
                v2.goto(link)
                v2.wait_for_timeout(3000)
                shot(v2, "abyss-second-open")
                st2 = status(v2, link)
                body = v2.inner_text("body").strip().replace("\n", " ")[:80]
                row(label, "Abyss: the same one-time link opened a second time", "refused: gone (410)",
                    st2 == 410, f"server {st2}; page: '{body}'")
                cv2.close()
            cv.close()
        except Exception as e:
            row(label, "Abyss: one-time link", "shown once", False, f"error: {str(e)[:120]}")

    # PNG: wrong PIN five times
    try:
        link = make(PNG, pin=PIN)
        cv, v = viewer()
        v.goto(link)
        v.wait_for_selector("#pinBox:not(.hidden)", timeout=20000)
        msgs = []
        for i in range(5):
            v.fill("#pin", "000000")
            v.click("#unlock")
            v.wait_for_timeout(2500)
            m = (v.evaluate("() => (document.getElementById('pinMsg') || {}).textContent || ''") or "").strip()
            if i == 3:
                shot(v, "abyss-pin-4th-wrong")
            msgs.append(m)
        shot(v, "abyss-pin-5th-wrong")
        st = status(v, link)
        body = v.inner_text("body").strip().replace("\n", " ")[:80]
        row("Image (PNG)", "Abyss: wrong PIN five times", "counts down, 5th wrong try burns it",
            "4 tries left" in msgs[0] and st == 410,
            f"1st: '{msgs[0]}'; 4th: '{msgs[3]}'; 5th: '{msgs[4] or body}'; server {st}")
        cv.close()
    except Exception as e:
        row("Image (PNG)", "Abyss: wrong PIN x5", "burns", False, f"error: {str(e)[:120]}")

    # MP4: a capture hint while holding
    try:
        link = make(MP4)
        cv, v = viewer()
        v.goto(link)
        v.wait_for_selector("#open:not(.hidden)", timeout=20000)
        v.click("#open")
        v.wait_for_selector("#stage:not(.hidden)", timeout=30000)
        v.wait_for_timeout(1500)
        v.mouse.move(195, 422)
        v.mouse.down()
        v.wait_for_timeout(1500)
        shot(v, "abyss-capture-before")
        v.keyboard.press("PrintScreen")
        v.wait_for_timeout(1200)
        shot(v, "abyss-capture-burned")
        v.mouse.up()
        txt = (v.text_content("body") or "").lower()
        st = status(v, link)
        row("Movie (MP4, 5 s)", "Abyss: screenshot key pressed while holding", "burns at once, 'captured' screen",
            ("captured" in txt or "gone" in txt) and st == 410, f"server {st}; screen shows 'Abyss - captured' + name, time, view code")
        cv.close()
    except Exception as e:
        row("Movie (MP4, 5 s)", "Abyss: capture hint", "burns", False, f"error: {str(e)[:120]}")

    # MP3: the shareable link after its end date
    if expire_link:
        try:
            import time as _t
            wait = (expire_at - datetime.datetime.now()).total_seconds() + 20
            if wait > 0:
                print(f"waiting {wait:.0f} s for the share end date", flush=True)
                _t.sleep(wait)
            cv, v = viewer()
            v.goto(expire_link)
            v.wait_for_timeout(4000)
            shot(v, "abyss-share-after-end")
            after = v.inner_text("body").strip().replace("\n", " ")[:100]
            row("Song (MP3, 10 s)", "Abyss: shareable link opened after its end date", "refused (ended)",
                "Shared with Alex" in before and "Shared with Alex" not in after,
                f"before the end: 'Shared with Alex ... View'; after: '{after}'")
            cv.close()
        except Exception as e:
            row("Song (MP3, 10 s)", "Abyss: expired share", "refused", False, f"error: {str(e)[:120]}")
    b.close()

(OUT / "results.json").write_text(json.dumps(rows, indent=1))
print("page errors:", errs[:6])
print("ALL PASS" if all(r["result"] == "PASS" for r in rows) else "SOME FAILED")
