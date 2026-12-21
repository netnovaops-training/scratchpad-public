#!/usr/bin/env python3
"""test_album_pw.py - Abyss albums in real Chrome (Playwright), 2026-11-24. Runs on the PC against the SANDBOX.

    ssh server@100.64.0.10 bash ~/sandbox/abyss-album/sb.sh up
    python test_album_pw.py OUT_DIR          (opens its own ssh tunnel for 18331 Abyss + 18332 Novashare)

Two origins, like live: Abyss http://127.0.0.1:18331 and Novashare http://127.0.0.1:18332 (the sandbox Caddy signs
Novashare in as the fake person jason and adds the drop key; this script never sees a secret). Each Playwright
context is one browser profile = one device. Checks: two Novashare devices registered and pinned; an album created on
device A is locked to both devices through the cross-origin keyring popup; the recovery code is shown once; 3 items
added; 2 links made; a recipient opens each and the album plays to "Done."; the one-time link is burned after the
view while the album stays; revoke one link (it shows nothing), the other still works; an item added later shows up
on an open link; device B unlocks the album with ITS keys and can edit; a profile with no device opens it with the
recovery code; a lifted finger on a one-time link (hold on) burns it; a non-admin gets 403; the server store holds
no plaintext; the alert file has opened / burned / revoked lines. Screenshots in OUT_DIR.
"""
import io
import pathlib
import subprocess
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB, NS = "http://127.0.0.1:18331", "http://127.0.0.1:18332"
ADMIN = "pw@example.test"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "album-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0


def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra else ""), flush=True)


def wait_until(fn, timeout=30):
    """Poll in Python (the Abyss CSP has no unsafe-eval, so no string wait_for_function)."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(0.25)
    return False


def nuc(cmd):
    return subprocess.run(["ssh", "-o", "BatchMode=yes", NUC, cmd], capture_output=True, text=True, timeout=120).stdout


def png(rgb, text):
    b = io.BytesIO()
    im = Image.new("RGB", (640, 420), rgb)
    im.save(b, "PNG")
    return {"name": text + ".png", "mimeType": "image/png", "buffer": b.getvalue()}


PDF = {"name": "notes.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4\n" + b"PW-ALBUM-PDF-PLAINTEXT " * 80 + b"\n%%EOF"}
FILES = [png((200, 40, 40), "red"), png((40, 200, 40), "green"), PDF]
LATER = png((40, 40, 220), "blue-later")

tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18331:127.0.0.1:18331",
                           "-L", "18332:127.0.0.1:18332", NUC])
time.sleep(3)
console = []
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])

        def ctx(name, admin=True, email=ADMIN):
            h = {"X-Auth-Email": email} if admin else {}
            c = b.new_context(viewport={"width": 1000, "height": 900}, color_scheme="dark", extra_http_headers=h)
            pg = c.new_page()
            pg.on("console", lambda m: console.append(f"{name}: {m.type}: {m.text}") if m.type in ("error", "warning") else None)
            pg.on("pageerror", lambda e: console.append(f"{name}: pageerror: {e}"))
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

        def keyring_allow(c, trigger):
            """Click something that opens the Novashare keyring popup, then Allow in it."""
            with c.expect_page(timeout=30000) as pop:
                trigger()
            kp = pop.value
            kp.wait_for_selector("#allow", state="visible", timeout=60000)
            kp.screenshot(path=str(out / "keyring.png"))
            kp.click("#allow")
            wait_until(lambda: kp.is_closed(), 30)

        # ---------------- two Novashare devices for jason, each pinning the other
        ca, pa = ctx("deviceA")
        cb, pb = ctx("deviceB")
        register(pa, "Jason laptop")
        register(pb, "Jason phone")
        ack_all(pa)
        ack_all(pb)
        check("two Novashare devices registered", pa.is_visible("#this-fp") and pb.is_visible("#this-fp"))

        # ---------------- non-admin
        cx, px = ctx("stranger", email="someone@example.test")
        r = px.goto(AB + "/album/")
        check("non-admin: /album/ -> 403", r.status == 403)
        r = px.request.get(AB + "/api/album/list")
        check("non-admin: /api/album/list -> 403", r.status == 403)
        cx.close()

        # ---------------- create on device A (keyring wraps to both devices)
        pa.goto(AB + "/album/")
        pa.wait_for_selector("#homeMsg")
        if not pa.eval_on_selector("#newBox", "e => e.open"):  # T1027: opens itself on an empty list
            pa.click("#newBox summary")
        pa.fill("#newName", "PW album")
        keyring_allow(ca, lambda: pa.click("#create"))
        pa.wait_for_selector("#recover:not(.hidden)", timeout=30000)
        code = pa.text_content("#recCode")
        check("recovery code shown once (8 groups of 4)", len(code.split("-")) == 8, code[:4] + "-...")
        pa.screenshot(path=str(out / "recovery.png"))
        pa.click("#recDone")
        pa.wait_for_selector("#openBox:not(.hidden)", timeout=30000)
        check("album open on device A with its name", pa.text_content("#pageTitle") == "PW album")
        check("locked to 2 devices", "2 devices" in pa.text_content("#keysText"), pa.text_content("#keysText"))
        aid = pa.url.split("#")[-1]

        # play settings: hold off, 3 s per photo (the hold rule is checked later)
        pa.click("details.card:has(#sHold) summary")
        pa.uncheck("#sHold")
        wait_until(lambda: "Saved" in pa.text_content("#sMsg"), 10)
        pa.click("#sSecs button:has-text('3 s')")
        wait_until(lambda: pa.get_attribute("#sSecs button:has-text('3 s')", "aria-pressed") == "true", 10)

        # ---------------- add 3 items
        pa.set_input_files("#file", FILES)
        check("3 items added", wait_until(lambda: pa.locator("#sheet .shot").count() == 3, 60), pa.text_content("#addMsg"))
        check("photo thumbnails decrypted in the browser", wait_until(lambda: pa.locator("#sheet .shot img").count() == 2, 30))
        pa.screenshot(path=str(out / "album.png"), full_page=True)

        def make_link(label, kind):
            prev = pa.input_value("#gurl") or ""
            pa.fill("#glabel", label)
            pa.click("#gkind button:has-text('%s')" % kind)
            pa.click("#gmake")
            wait_until(lambda: (pa.input_value("#gurl") or prev) != prev and label in pa.text_content("#grants"), 30)
            return pa.input_value("#gurl")

        once = make_link("Casey", "One view")
        openl = make_link("Kim", "Until I revoke it")
        check("2 links made, each its own URL with #k=", once != openl and "/a/" in once and "#k=" in openl)

        # ---------------- recipients
        cr, pr = ctx("recipient", admin=False)

        def watch(url, n_items):
            """Open a link in a fresh tab and wait for Done. Returns the highest part index shown."""
            p = cr.new_page()
            p.on("pageerror", lambda e: console.append("recipient: pageerror: %s" % e))
            p.goto(url)
            if not wait_until(lambda: p.is_visible("#open"), 30):
                txt = p.text_content("body") or ""
                p.close()
                return -2, txt.strip()[:60]
            p.click("#open")
            seen = -1
            end = time.time() + 3 * n_items + 25
            while time.time() < end:
                try:
                    seen = max(seen, p.evaluate("() => window.__abyssPart ?? -1"))
                    if p.locator("#void").count() and p.text_content("#void") == "Done.":
                        break
                except Exception:
                    pass
                time.sleep(0.3)
            txt = p.text_content("#void") if p.locator("#void").count() else ""
            p.close()
            return seen, txt

        seen, txt = watch(once, 3)
        check("one-time link: the album plays through all 3 to Done.", seen == 2 and txt == "Done.", (seen, txt))
        seen, txt = watch(once, 3)
        check("one-time link after the view: nothing there", seen == -2 and "This link has ended" in txt, txt)
        seen, txt = watch(openl, 3)
        check("until-revoked link: plays all 3", seen == 2 and txt == "Done.", (seen, txt))
        seen, txt = watch(openl, 3)
        check("until-revoked link: opens again", seen == 2 and txt == "Done.", (seen, txt))
        pa.goto(AB + "/album/#" + aid)
        pa.reload()
        check("device A must unlock again after a reload (key only in memory)", wait_until(lambda: pa.is_visible("#unlockOne"), 20))
        keyring_allow(ca, lambda: pa.click("#unlockOne"))
        check("device A unlocked with its own keys", wait_until(lambda: pa.is_visible("#openBox"), 30))
        wait_until(lambda: "Casey" in pa.text_content("#grants"), 10)
        g = pa.text_content("#grants")
        check("the one-time link shows Burned (viewed to the end); album still there",
              "Burned" in g and "viewed to the end" in g and pa.locator("#sheet .shot").count() == 3, g[:200])
        check("views counted on the open link", "2 views" in g, g[:200])

        # ---------------- revoke one, the other still works; add later
        third = make_link("Ana", "Until I revoke it")
        pa.once("dialog", lambda d: d.accept())
        pa.click("button[aria-label='Revoke the link for Kim']")
        check("revoke: Kim's link shows Revoked", wait_until(lambda: "Revoked" in pa.text_content("#grants"), 20))
        seen, txt = watch(openl, 3)
        check("revoked link shows nothing", seen == -2 and "This link has ended" in txt, txt)
        pa.set_input_files("#file", [LATER])
        check("an item added later", wait_until(lambda: pa.locator("#sheet .shot").count() == 4, 60))
        seen, txt = watch(third, 4)
        check("the other open link still works and sees the new 4th item", seen == 3 and txt == "Done.", (seen, txt))

        # ---------------- device B: its own keys open the album and it can edit
        pb.goto(AB + "/album/")
        wait_until(lambda: pb.locator("#albums li").count() == 1, 20)
        keyring_allow(cb, lambda: pb.click("#unlock"))
        check("device B unlocks with ITS keys and reads the name", wait_until(lambda: "PW album" in pb.text_content("#albums"), 30))
        pb.click("#albums li button")
        pb.wait_for_selector("#openBox:not(.hidden)", timeout=30000)
        pb.fill("#name", "PW album renamed")
        pb.click("#rename")
        check("device B can edit (rename)", wait_until(lambda: pb.text_content("#pageTitle") == "PW album renamed", 20))

        # ---------------- no device: the recovery code
        cc, pc = ctx("nodevice")
        pc.goto(AB + "/album/#" + aid)
        pc.wait_for_selector("#recIn", state="visible", timeout=30000)
        pc.fill("#recIn", code)
        pc.click("#recUse")
        check("recovery code opens the album on a browser with no device",
              wait_until(lambda: pc.is_visible("#openBox") and pc.text_content("#pageTitle") == "PW album renamed", 20))

        # ---------------- hold on: lifting the finger early burns a one-time link
        pa.click("details.card:has(#sHold) summary")
        pa.check("#sHold")
        wait_until(lambda: "Saved" in pa.text_content("#sMsg"), 10)
        lee = make_link("Lee", "One view")
        p = cr.new_page()
        p.goto(lee)
        p.wait_for_selector("#open", state="visible", timeout=30000)
        p.click("#open")
        p.wait_for_selector("#stage:not(.hidden)", timeout=30000)
        p.mouse.move(500, 450)
        p.mouse.down()
        wait_until(lambda: p.evaluate("() => window.__abyssPart ?? -1") >= 0, 20)
        p.screenshot(path=str(out / "viewer-holding.png"))
        p.mouse.up()
        time.sleep(1)
        p.screenshot(path=str(out / "viewer-burned.png"))
        p.close()
        pa.reload()
        keyring_allow(ca, lambda: pa.click("#unlockOne"))
        wait_until(lambda: "Lee" in pa.text_content("#grants"), 20)
        g = pa.text_content("#grants")
        check("lifted finger burned the one-time link (reason shown)", "finger lifted" in g, g[:300])
        pa.screenshot(path=str(out / "links.png"), full_page=True)

        check("no page errors (CSP, script)", not [x for x in console if "pageerror" in x or "Content Security Policy" in x],
              [x for x in console if "pageerror" in x or "Content Security Policy" in x][:3])
        b.close()

    # ---------------- the server side
    scan = ("import os; b=b''.join(open(os.path.join(d,f),'rb').read() for d,_,fs in os.walk('/data') for f in fs); "
            "print(len(b), sum(m in b for m in (b'IHDR', b'PW-ALBUM-PDF', b'%PDF', b'PW album')))")
    o = nuc("docker exec abyssalbum-sb-abyss-1 python -c \"%s\"" % scan).split()
    check("server store: no plaintext (PNG header, PDF, album name)", len(o) == 2 and int(o[0]) > 0 and o[1] == "0", o)
    al = nuc("docker exec abyssalbum-sb-abyss-1 sh -c 'grep -c \"was opened\" /alerts/abyss.alert; "
             "grep -c \"was burned\" /alerts/abyss.alert; grep -c \"was revoked\" /alerts/abyss.alert; "
             "grep -c \"@\" /alerts/abyss.alert'").split()
    check("alert file: opened, burned, revoked lines; no email", len(al) == 4 and al[0] != "0" and al[1] != "0"
          and al[2] != "0" and al[3] == "0", al)
finally:
    tunnel.terminate()

print("ALL PASS" if not fails else "SOME FAILED (%d)" % fails, flush=True)
sys.exit(1 if fails else 0)
