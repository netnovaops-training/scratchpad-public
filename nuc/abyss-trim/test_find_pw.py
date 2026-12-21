#!/usr/bin/env python3
"""test_find_pw.py - Abyss step 3 "Find" browser check (Playwright + real Chrome), 2026-11-24.

Runs on the PC against the SANDBOX (compose project abyssfind-sb on the NUC; never the live Abyss), through its
Caddy (which adds the proxy secret) over an SSH tunnel:

    ssh -N -L 18322:127.0.0.1:8322 server@100.64.0.10
    python test_find_pw.py http://127.0.0.1:18322

Checks: no sign-in = 403 for /new and the Find API; /new shows "From library" with a Find tab; the offline source
is labelled "offline"; a search finds the known PDF (PC stand-in), the known video (by type filter) and the known
PDF on the Pi (the REAL read-only rclone SFTP mount); a photo row has a server thumbnail; the three are picked,
fetched to the page, encrypted in the browser and sent; the server stored ciphertext only (no PDF/MP4/JPEG markers).
"""
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18322").rstrip("/")
ADMIN = "pw@example.test"
ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + extra + "]") if extra else ""), flush=True)


def wait_until(fn, timeout=20):
    """Poll in Python: the Abyss CSP (no unsafe-eval) refuses Playwright's string wait_for_function."""
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.2)
    raise TimeoutError("condition not met in %ss" % timeout)


SCAN = ("import os; b=[open(os.path.join(d,f),'rb').read() for d,_,fs in os.walk('/data') for f in fs if f.startswith('blob')]; "
        "print(len(b), sum(len(x) for x in b), sum(any(m in x for m in (b'%PDF', b'ftypisom', b'JFIF', b'Abyss Find sandbox')) for x in b))")


def server_blobs():
    """(blob files, bytes, blobs holding a plaintext marker) in the SANDBOX container's /data."""
    out = subprocess.run(["ssh", "-o", "BatchMode=yes", "server@100.64.0.10", "docker", "exec", "abyssfind-sb-abyss-1",
                          "python", "-c", '"%s"' % SCAN], capture_output=True, text=True, timeout=60).stdout.split()
    return tuple(int(x) for x in out) if len(out) == 3 else (0, 0, -1)


def search(page, words, kind=""):
    """Type words in the Find box (and pick a type chip), then wait for the rows to settle."""
    if kind:
        page.click("#findKind button:has-text('%s')" % kind)
    page.fill("#findQ", words)
    time.sleep(0.6)                                   # past the 250 ms typing pause, so the new search has started
    wait_until(lambda: not page.text_content("#findMsg").startswith("Searching"), 20)
    return page.eval_on_selector_all("#findList .frow b", "els => els.map(e => e.textContent)")


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    anon = browser.new_context()
    ap = anon.new_page()
    check("no sign-in: /new and /api/library/find -> 403",
          ap.goto(BASE + "/new").status == 403 and ap.goto(BASE + "/api/library/find?q=known").status == 403
          and ap.goto(BASE + "/api/library/find/file?src=pc-documents&path=Taxes/Sandbox-Known-Report.pdf").status == 403)
    ctx = browser.new_context(viewport={"width": 420, "height": 900}, extra_http_headers={"X-Auth-Email": ADMIN})
    errors = []
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(BASE + "/new")
    pg.wait_for_selector("#libOpen:not(.hidden)", timeout=15000)
    pg.click("#libOpen")
    pg.wait_for_selector("#tabFind:not(.hidden)", timeout=10000)
    pg.click("#tabFind")
    check("Find tab selected (aria-selected)", pg.get_attribute("#tabFind", "aria-selected") == "true")
    wait_until(lambda: pg.locator("#findSrc button").count() > 3)
    chips = pg.eval_on_selector_all("#findSrc button", "els => els.map(e => e.textContent)")
    check("the unmounted PC source shows 'offline' (no error)", "pc-offline · offline" in chips, str(chips))
    check("the real Pi mount is online", "pi-sbtest" in chips, str(chips))
    names = search(pg, "Sandbox Known Report")
    check("search finds the known PDF", names == ["Sandbox-Known-Report.pdf"], str(names))
    meta = pg.text_content("#findList .frow small")
    check("row shows size, date and source", " KB · " in meta and "pc-documents" in meta, meta)
    pg.click("#findList .frow:has-text('Sandbox-Known-Report.pdf')")
    names = search(pg, "known", kind="Videos")
    check("type filter Videos + search finds the known video", names == ["Sandbox-Known-Clip.mp4"], str(names))
    pg.click("#findList .frow:has-text('Sandbox-Known-Clip.mp4')")
    names = search(pg, "Pi Known", kind="All")
    check("search finds the PDF on the Pi (real read-only SFTP mount)", names == ["Pi-Known-Test.pdf"], str(names))
    pg.click("#findList .frow:has-text('Pi-Known-Test.pdf')")
    search(pg, "Sandbox Known Photo")
    ok = pg.evaluate("() => { const i = document.querySelector('#findList .fpic img'); return i ? i.decode().then(() => i.naturalWidth > 0, () => false) : false; }")
    check("photo row has a server thumbnail", ok is True)
    names = search(pg, "Sandbox", kind="Photos")
    check("photos source (Synology Photos layout): Library/YYYY/MM and MobileBackup photos found",
          {"Sandbox-Library-Photo.jpg", "Sandbox-Phone-Backup.jpg"} <= set(names), str(names))
    pg.click("#findKind button:has-text('All')")
    names = search(pg, "secret not listed")
    check("hidden folder files are not found", names == [], str(names))
    check("picked 3: the Add button counts 3", pg.text_content("#libAdd") == "Add 3", pg.text_content("#libAdd"))
    pg.click("#libAdd")
    wait_until(lambda: pg.locator("#thumbs .thumb").count() == 3, 60)
    check("3 found files added to the album", pg.locator("#thumbs .thumb").count() == 3)
    before = server_blobs()
    pg.fill("#to", "PW Find")
    pg.click("#go")
    pg.wait_for_selector("#done:not(.hidden)", timeout=60000)
    link = pg.input_value("#out")
    check("the one-time link is made (#k= key in the link)", "/v/" in link and "#k=" in link, link[:40])
    after = server_blobs()
    check("server stored ciphertext only: one more blob, no PDF/MP4/JPEG markers",
          after[0] == before[0] + 1 and after[2] == 0, "before %s after %s" % (before, after))
    check("no page errors", not errors, "; ".join(errors[:3]))
    browser.close()

print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
