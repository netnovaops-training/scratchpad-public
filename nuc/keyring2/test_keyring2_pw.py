#!/usr/bin/env python3
"""test_keyring2_pw.py - keyring2 (2026-11-24): Abyss /album/ + /shares <-> the Novashare keyring by FULL-PAGE
REDIRECT, in real Chrome (Playwright). Runs on the PC against the sandbox (or, with --live, read-only checks only).

    ssh server@100.64.0.10 bash ~/sandbox/keyring2/sb.sh up
    python test_keyring2_pw.py OUT_DIR      (opens its own ssh tunnel: 18341 Abyss, 18342 Novashare)

Why: on Android (Brave, the installed app) the old keyring popup opened as a plain tab with NO window.opener and
said "Open this from an Abyss album page." Every context here has window.opener forced to null and window.open
disabled (an init script), so any popup use fails the test. Device A = desktop Chrome, device B = Pixel 7 emulation
(mobile Chrome UA, touch, small screen). Checks: albums create (recovery code first, then the redirect locks it to
both devices, inbox hop included), add an item, make a link; B unlocks with ITS keys, adds, links; managed shares on
B: new item + version + link, unlocks on A; lock to devices again; Don't allow comes back cleanly; a profile with no
device uses the recovery code; the answer fragment is gone from the address bar; no keyring answer is in a query
string; the replay of an answer is refused.
"""
import io
import pathlib
import subprocess
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB, NS = "http://127.0.0.1:18341", "http://127.0.0.1:18342"
ADMIN = "pw@example.test"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "keyring2-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0
NOOPENER = """(() => {
  try { Object.defineProperty(window, 'opener', {get: () => null, set: () => {}, configurable: false}); } catch (e) {}
  window.open = function () { window.__popupTried = (window.__popupTried || 0) + 1; return null; };
})();"""


def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra)[:200] + "]") if extra else ""), flush=True)


def wait_until(fn, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(0.25)
    return False


def png(rgb, text):
    b = io.BytesIO()
    Image.new("RGB", (640, 420), rgb).save(b, "PNG")
    return {"name": text + ".png", "mimeType": "image/png", "buffer": b.getvalue()}


PDF = {"name": "v1.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4\n" + b"KEYRING2-PDF " * 80 + b"\n%%EOF"}
tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18341:127.0.0.1:18341",
                           "-L", "18342:127.0.0.1:18342", NUC])
time.sleep(3)
console, urls = [], []
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])

        def ctx(name, mobile=False, admin=True):
            opts = dict(pw.devices["Pixel 7"]) if mobile else {"viewport": {"width": 1000, "height": 900}}
            opts.pop("default_browser_type", None)
            c = b.new_context(color_scheme="dark", extra_http_headers={"X-Auth-Email": ADMIN} if admin else {}, **opts)
            c.add_init_script(NOOPENER)
            pg = c.new_page()
            pg.on("console", lambda m: console.append(f"{name}: {m.type}: {m.text}") if m.type in ("error", "warning") else None)
            pg.on("pageerror", lambda e: console.append(f"{name}: pageerror: {e}"))
            pg.on("framenavigated", lambda f: urls.append(f.url) if f == pg.main_frame else None)
            return c, pg

        def register(pg, label):
            pg.goto(NS + "/devices")
            pg.wait_for_selector('body[data-ready="1"]', timeout=60000)
            pg.fill("#label", label)
            pg.click("#register")
            pg.wait_for_selector("#this-fp", timeout=60000)

        def ack_all(pg):
            pg.goto(NS + "/devices")
            pg.wait_for_selector('body[data-ready="1"]', timeout=60000)
            for sel in pg.eval_on_selector_all("[data-ack]", "els => els.map(e => e.dataset.ack)"):
                pg.click('[data-ack="%s"]' % sel)
                pg.wait_for_selector('body[data-ready="1"]', timeout=60000)

        def keyring(pg, trigger, allow=True, shot=None):
            """Click something that sends THIS tab to the keyring; Allow (or Don't allow) there; wait to be back."""
            trigger()
            ok = wait_until(lambda: pg.url.startswith(NS + "/keyring") and pg.is_visible("#allow"), 60)
            if not ok:
                msgs = pg.eval_on_selector_all(".msg", "els => els.map(e => e.id + ': ' + e.textContent).filter(t => !t.endsWith(': '))") if pg.url.startswith(AB) else []
                return False, (pg.url, pg.text_content("#support") if pg.url.startswith(NS) else msgs)
            if shot:
                pg.screenshot(path=str(out / shot))
            check("keyring: the request fragment is cleared from the address bar", pg.url == NS + "/keyring", pg.url)
            pg.click("#allow" if allow else "#deny")
            back = wait_until(lambda: pg.url.startswith(AB) and "#kr=" not in pg.url, 60)
            return back, pg.url

        def file_count(pg):
            return pg.locator("#sheet .shot").count()

        def make_link(pg, label):
            pg.fill("#glabel", label)
            pg.click("#gmake")
            wait_until(lambda: "#k=" in (pg.input_value("#gurl") or ""), 30)
            return pg.input_value("#gurl")

        ca, pa = ctx("A-desktop")
        cb, pb = ctx("B-pixel7", mobile=True)
        register(pa, "Jason laptop")
        register(pb, "Jason phone")
        ack_all(pa)
        ack_all(pb)
        check("two Novashare devices registered (B is a Pixel 7 emulation)", pa.is_visible("#this-fp") and pb.is_visible("#this-fp"))
        check("B really is mobile Chrome", "Mobile" in pb.evaluate("navigator.userAgent") and pb.evaluate("window.opener") is None)

        # ---------------- album on A: recovery code first, then the redirect locks it (inbox hop + Allow)
        pa.goto(AB + "/album/")
        pa.wait_for_selector("#homeMsg")
        pa.click("#newBox summary")
        pa.fill("#newName", "KR2 album")
        pa.click("#create")
        pa.wait_for_selector("#recover:not(.hidden)", timeout=30000)
        code = pa.text_content("#recCode")
        check("album: recovery code shown first (8 groups)", len(code.split("-")) == 8)
        back, u = keyring(pa, lambda: pa.click("#recDone"), shot="keyring-desktop.png")
        check("album create: keyring by redirect (no popup), Allow, back on /album/", back, u)
        pa.wait_for_selector("#openBox:not(.hidden)", timeout=30000)
        check("album open on A with its name", pa.text_content("#pageTitle") == "KR2 album", pa.text_content("#pageTitle"))
        check("locked to 2 devices", wait_until(lambda: "2 devices" in pa.text_content("#keysText"), 10), pa.text_content("#keysText"))
        check("the #kr= answer is gone from the address bar", "#kr=" not in pa.url and "kr=" not in pa.url, pa.url)
        aid = pa.url.split("#")[-1]
        pa.set_input_files("#file", [png((200, 40, 40), "red"), PDF])
        check("album: 2 items added on A", wait_until(lambda: file_count(pa) == 2, 60), pa.text_content("#addMsg"))
        la = make_link(pa, "Casey")
        check("album: link made on A", "/a/" in la and "#k=" in la, la[:40])

        # ---------------- B (Pixel 7) unlocks with ITS keys, adds, links
        pb.goto(AB + "/album/")
        pb.wait_for_selector("#albums li", timeout=30000)
        back, u = keyring(pb, lambda: pb.click("#unlock"), shot="keyring-mobile.png")
        check("album unlock on B (mobile): redirect, Allow, back", back, u)
        check("B reads the album name", wait_until(lambda: "KR2 album" in pb.text_content("#albums"), 20), pb.text_content("#albums"))
        pb.click("#albums li button")
        pb.wait_for_selector("#openBox:not(.hidden)", timeout=30000)
        pb.set_input_files("#file", [png((40, 200, 40), "green")])
        check("album: item added on B (mobile)", wait_until(lambda: file_count(pb) == 3, 60), pb.text_content("#addMsg"))
        lb = make_link(pb, "Kim")
        check("album: link made on B (mobile)", "/a/" in lb and "#k=" in lb)
        pb.screenshot(path=str(out / "album-mobile.png"), full_page=True)

        # ---------------- recipient opens the link B made
        cr, pr = ctx("recipient", admin=False)
        pr.goto(lb)
        check("recipient: B's link opens", wait_until(lambda: pr.is_visible("#open"), 30))
        cr.close()

        # ---------------- lock to devices again (B), Don't allow (A)
        pb.locator("#relock").evaluate("e => e.click()")
        ok = wait_until(lambda: pb.url.startswith(NS + "/keyring") and pb.is_visible("#allow"), 60)
        pb.click("#allow")
        check("album relock on B: back and 'Locked to 2 devices.'",
              ok and wait_until(lambda: "Locked to 2 devices." in pb.text_content("#keysMsg"), 60), pb.text_content("#keysMsg"))
        check("album still open on B after relock (key kept)", pb.is_visible("#openBox") and pb.text_content("#pageTitle") == "KR2 album")
        pa.locator("#relock").evaluate("e => e.click()")
        ok = wait_until(lambda: pa.url.startswith(NS + "/keyring") and pa.is_visible("#deny"), 60)
        pa.click("#deny")
        check("Don't allow: back on Abyss with the reason, album still open (key kept)",
              ok and wait_until(lambda: "Not allowed" in pa.text_content("#keysMsg"), 60) and pa.is_visible("#openBox"),
              pa.text_content("#keysMsg"))

        # ---------------- replay: an old #kr= answer must not work twice
        kr_urls = [x for x in urls if "#kr=" in x]
        check("answers came back in the fragment only (never ?kr=)", kr_urls and not [x for x in urls if "?kr=" in x or "&kr=" in x])
        pa.goto(kr_urls[0])
        check("replayed answer refused (single use)", wait_until(lambda: "old or was already used" in pa.text_content("#lockMsg"), 30),
              pa.text_content("#lockMsg"))

        # ---------------- recovery code path (a profile that is no Novashare device)
        cc, pc = ctx("C-no-device")
        pc.goto(AB + "/album/#" + aid)
        pc.wait_for_selector("#recIn", state="visible", timeout=30000)
        pc.fill("#recIn", code)
        pc.click("#recUse")
        check("recovery code opens the album on C", wait_until(lambda: pc.is_visible("#openBox"), 30))
        pc.locator("#relock").evaluate("e => e.click()")
        back = wait_until(lambda: pc.url.startswith(AB) and "not one of your Novashare devices" in (pc.text_content("#keysMsg") or ""), 60)
        check("C (no device) relock: the keyring sends it back with the reason", back, pc.url)
        cc.close()

        # ---------------- managed shares on B (mobile): new item + version + link
        pb.goto(AB + "/shares")
        pb.wait_for_selector("#homeMsg")
        pb.click("#newBox summary")
        pb.fill("#newName", "kr2-item")
        pb.click("#create")
        pb.wait_for_selector("#recover:not(.hidden)", timeout=30000)
        back, u = keyring(pb, lambda: pb.click("#recDone"))
        check("shares create on B (mobile): keyring by redirect, back", back, u)
        pb.wait_for_selector("#openBox:not(.hidden)", timeout=30000)
        check("shares item locked to 2 devices", wait_until(lambda: "2 devices" in pb.text_content("#keysText"), 10), pb.text_content("#keysText"))
        pb.set_input_files("#file", PDF)
        check("shares: version added on B", wait_until(lambda: "New version added" in pb.text_content("#addMsg"), 60), pb.text_content("#addMsg"))
        ls_ = make_link(pb, "Lee")
        check("shares: link made on B", "#k=" in ls_, ls_[:40])
        pb.locator("#relock").evaluate("e => e.click()")
        ok = wait_until(lambda: pb.url.startswith(NS + "/keyring") and pb.is_visible("#allow"), 60)
        pb.click("#allow")
        check("shares relock on B: 'Locked to 2 devices.'", ok and wait_until(lambda: "Locked to 2 devices." in pb.text_content("#keysMsg"), 60),
              pb.text_content("#keysMsg"))

        # ---------------- A unlocks the shares item
        pa.goto(AB + "/shares")
        pa.wait_for_selector("#items li", timeout=30000)
        back, u = keyring(pa, lambda: pa.click("#unlock"))
        check("shares unlock on A: back, 'Unlocked 1.'", back and wait_until(lambda: "Unlocked 1." in pa.text_content("#lockMsg"), 20),
              pa.text_content("#lockMsg"))
        pa.click("#items li button")
        pa.wait_for_selector("#openBox:not(.hidden)", timeout=30000)
        pa.set_input_files("#file", {"name": "v2.pdf", "mimeType": "application/pdf", "buffer": PDF["buffer"] + b" v2"})
        check("shares: version 2 added on A", wait_until(lambda: "New version added" in pa.text_content("#addMsg"), 60))
        pa.screenshot(path=str(out / "shares-desktop.png"), full_page=True)

        tried = [p.evaluate("window.__popupTried || 0") for p in (pa, pb)]
        check("no page ever tried window.open", tried == [0, 0], tried)
        ca.close()
        cb.close()
        b.close()
finally:
    tunnel.terminate()
    errs = [c for c in console if "pageerror" in c or ": error:" in c]
    print("console errors:", len(errs))
    for c in errs[:15]:
        print("   ", c[:220])
print("ALL PASS" if not fails else "SOME FAILED (%d)" % fails, flush=True)
sys.exit(1 if fails else 0)
