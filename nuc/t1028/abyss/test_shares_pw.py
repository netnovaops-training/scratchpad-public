#!/usr/bin/env python3
"""test_shares_pw.py - Abyss MANAGED SHARES in real Chrome (Playwright), 2026-11-24. Runs on the PC against the SANDBOX.

    ssh server@100.64.0.10 bash ~/sandbox/abyss-shares/shares-sb.sh up
    python test_shares_pw.py OUT_DIR          (opens its own ssh tunnel for 18347)

Admin context = Jason's browser (sends X-Auth-Email; the sandbox Caddy adds the proxy secret; no keyring origin, so
the page offers "recovery code only"). Recipient contexts send nothing. Checks: /shares makes the named item "guide",
shows its recovery code, uploads v1 then v2 (history with dates); makes a GUEST link (labelled Guest, loan picked by
default: "returns on", 1 download) and a normal zip link; the guest opens it, Download gives v2 byte for byte, the
second Download says no downloads left; the zip link saves a .zip holding v2 under its name; Jason's list shows the
Guest badge, "1 of 1 downloads", "gave v2"; revoke the zip link -> its page shows nothing; no page errors.
"""
import io
import os
import pathlib
import subprocess
import sys
import time
import zipfile

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://127.0.0.1:18347"
ADMIN = "pw@example.test"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "shares-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0


def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra else ""), flush=True)


V1 = b"%PDF-1.4\n% PW-MANAGED-V1-PLAINTEXT\n" + os.urandom(4000)
V2 = b"%PDF-1.4\n% PW-MANAGED-V2-PLAINTEXT\n" + os.urandom(4000)

def wf(page, expr, timeout=30):
    """Wait until a JS expression is true (polled with evaluate: the page CSP forbids wait_for_function's eval)."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            if page.evaluate("() => !!(" + expr + ")"):
                return True
        except Exception:
            pass
        time.sleep(0.25)
    raise TimeoutError(expr)


tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18347:127.0.0.1:18347", NUC])
time.sleep(3)
errors = []
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])

        def ctx(admin):
            c = b.new_context(viewport={"width": 1000, "height": 1000}, color_scheme="dark", accept_downloads=True,
                              extra_http_headers={"X-Auth-Email": ADMIN} if admin else {})
            c.on("page", lambda pg: pg.on("pageerror", lambda e: errors.append(str(e))))
            return c

        jc = ctx(True)
        jp = jc.new_page()
        jp.on("dialog", lambda d: d.accept())                     # "recovery code only?" and "Revoke ...?"
        jp.goto(AB + "/shares")
        jp.wait_for_selector("#homeMsg")
        if not jp.eval_on_selector("#newBox", "e => e.open"):  # T1027: opens itself on an empty list
            jp.click("#newBox summary")
        jp.fill("#newName", "guide")
        jp.click("#create")
        jp.wait_for_selector("#recover:not(.hidden)")
        code = jp.text_content("#recCode") or ""
        check("/shares makes 'guide' and shows a recovery code once", len(code.replace("-", "")) == 32)
        jp.click("#recDone")
        jp.wait_for_selector("#openBox:not(.hidden)")
        jp.set_input_files("#file", {"name": "guide-v1.pdf", "mimeType": "application/pdf", "buffer": V1})
        wf(jp, "document.getElementById('addMsg').textContent.includes('New version')")
        jp.set_input_files("#file", {"name": "guide-v2.pdf", "mimeType": "application/pdf", "buffer": V2})
        wf(jp, "document.querySelectorAll('#versions li').length === 2")
        vt = jp.text_content("#versions") or ""
        check("two versions listed with names and dates", "v1  guide-v1.pdf" in vt and "v2  guide-v2.pdf" in vt and "added" in vt, vt[:120])

        def make_link(label, guest=False, zip_=False, max_dl=None):
            jp.fill("#glabel", label)
            if guest:
                jp.check("#gguest")
            jp.click("#gmode button:has-text('Download')")
            if max_dl:
                jp.fill("#gdl", str(max_dl))
            if zip_:
                jp.check("#gzip")
            jp.click("#gmake")
            wf(jp, "document.getElementById('gurl').value.includes('#k=')")
            u = jp.input_value("#gurl")
            jp.evaluate("document.getElementById('gurl').value = ''")
            if guest:
                jp.uncheck("#gguest")
                jp.uncheck("#gloan")
            return u

        g_url = make_link("Visitor", guest=True, max_dl=1)
        z_url = make_link("Zipper", zip_=True)
        jp.screenshot(path=str(out / "1-shares.png"), full_page=True)

        # ---- the guest
        gc = ctx(False)
        gp = gc.new_page()
        gp.goto(g_url)
        wf(gp, "document.getElementById('title').textContent.startsWith('Guest pass')")
        line = gp.text_content("#line") or ""
        check("guest page: 'Guest pass for Visitor', a loan that 'returns on' a date, 1 download left",
              gp.text_content("#title") == "Guest pass for Visitor" and "returns on" in line and "1 download left" in line, line)
        gp.click("#open")
        gp.wait_for_selector("#dl:not(.hidden)")
        with gp.expect_download() as d:
            gp.click("#dl")
        data = pathlib.Path(d.value.path()).read_bytes()
        check("guest Download = the NEWEST version (v2) byte for byte, its file name",
              data == V2 and d.value.suggested_filename == "guide-v2.pdf", d.value.suggested_filename)
        wf(gp, "!document.getElementById('dl').dataset.busy")
        gp.click("#dl")
        wf(gp, "document.getElementById('after').textContent.includes('No downloads left')")
        check("guest's second Download hits the limit: 'No downloads left'", True)
        gp.screenshot(path=str(out / "2-guest-limit.png"), full_page=True)

        # ---- the zip link
        zp = ctx(False).new_page()
        zp.goto(z_url)
        zp.wait_for_selector("#open:not(.hidden)")
        zp.click("#open")
        zp.wait_for_selector("#dl:not(.hidden)")
        with zp.expect_download() as d:
            zp.click("#dl")
        zbytes = pathlib.Path(d.value.path()).read_bytes()
        with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
            names = zf.namelist()
            inner = zf.read(names[0]) if names else b""
            bad = zf.testzip()
        check("zip link saves guide-v2.zip holding guide-v2.pdf = v2 (CRC good)",
              d.value.suggested_filename == "guide-v2.zip" and names == ["guide-v2.pdf"] and inner == V2 and bad is None,
              (d.value.suggested_filename, names))

        # ---- Jason's list
        # 11-24 keyring2: this browser now remembers the item key (IndexedDB), so a reload no longer locks it.
        # A fresh admin context has no saved key: the item is locked there and the recovery code must open it.
        url = jp.url
        jp = ctx(True).new_page()
        jp.on("dialog", lambda d: d.accept())
        jp.goto(url)
        jp.wait_for_selector("#lockedBox:not(.hidden)")
        jp.fill("#recIn", code)
        jp.click("#recUse")
        jp.wait_for_selector("#openBox:not(.hidden)")
        wf(jp, "document.querySelectorAll('#grants li').length === 2")
        rows = jp.locator("#grants li").all_text_contents()
        vis = next((r for r in rows if r.startswith("Visitor")), "")
        check("list: the guest row has the Guest + Loan badges, '1 of 1 downloads', 'gave v2'",
              "Guest" in vis and "Loan" in vis and "1 of 1 downloads" in vis and "gave v2" in vis, vis)
        check("recovery code unlocks the item on a fresh page", True)
        jp.click("#grants li:has-text('Zipper') button:has-text('Revoke')")
        wf(jp, "[...document.querySelectorAll('#grants li')].some(l => l.textContent.startsWith('Zipper') && l.textContent.includes('Revoked'))")
        zp2 = ctx(False).new_page()
        zp2.goto(z_url)
        wf(zp2, "((document.getElementById('void') || {}).textContent || '').startsWith('AbyssThis link has ended')")
        check("revoked zip link shows 'This link has ended'", True)
        jp.screenshot(path=str(out / "3-list.png"), full_page=True)
        b.close()
finally:
    tunnel.terminate()

check("no page errors", not errors, errors[:3])
print("ALL PASS" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
