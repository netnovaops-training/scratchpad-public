#!/usr/bin/env python3
"""test_passkey_pw.py - Abyss owner PASSKEY unlock in real Chrome (Playwright), 2026-12-05 autopilot.
P2-SEC-abyss-passkey-re-check-step-up, build step 4 (browser half; the server half is test_ownerpasskey.py).

    ssh server@100.64.0.10 bash ~/sandbox/abyss-pk-sb/pk-sb.sh up
    python test_passkey_pw.py OUT_DIR          (opens its own ssh tunnel for 18349)

The sandbox runs with ABYSS_PUBLIC_URL=http://localhost:18349 because WebAuthn refuses an IP address as rpId and
needs a secure context (localhost counts). The passkey is Chrome's CDP virtual authenticator with hasPrf
(prf_probe.py proved it returns PRF on create and get, 2026-12-05).

Checks: set a PIN, make an album (it gets a PIN wrap), add a passkey with the PIN; no request body ever carries a
PRF result (register's clientExtensionResults is {}); the server lists 1 passkey; wipe this browser's own key store
(IndexedDB abyss-local = what another browser looks like) and reload: the page is locked and offers "Unlock with
passkey"; one tap unlocks and the album's name shows again; a browser without the passkey's PRF hides the button
after one try; a PIN change drops the passkey; no page errors.
"""
import json
import pathlib
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://localhost:18349"
ADMIN = "pw@example.test"
PIN, PIN2 = "24681357", "13572468"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "passkey-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0


def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra)[:300] + "]") if extra else ""), flush=True)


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


def authenticator(page, prf=True):
    cdp = page.context.new_cdp_session(page)
    cdp.send("WebAuthn.enable")
    cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {
        "protocol": "ctap2", "ctap2Version": "ctap2_1", "transport": "internal", "hasResidentKey": True,
        "hasUserVerification": True, "isUserVerified": True, "automaticPresenceSimulation": True, "hasPrf": prf}})
    return cdp


tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18349:127.0.0.1:18349", NUC])
time.sleep(3)
errors, posts = [], []
try:
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
        c = br.new_context(viewport={"width": 390, "height": 844}, extra_http_headers={"X-Auth-Email": ADMIN})
        p = c.new_page()
        p.on("pageerror", lambda e: errors.append("pageerror: %s" % e))
        p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        p.on("request", lambda r: posts.append((r.url, r.post_data or "")) if r.method == "POST" else None)
        authenticator(p, prf=True)

        p.goto(AB + "/album/")
        p.wait_for_selector("#homeMsg")
        # 1) PIN on
        p.click("#pinCard summary")
        p.fill("#pinNew", PIN)
        p.fill("#pinNew2", PIN)
        p.click("#pinSave")
        check("PIN set", wait_until(lambda: "PIN set" in p.text_content("#pinMsg"), 60), p.text_content("#pinMsg"))
        # 2) an album, made while the PIN is on (so it carries a pwrap)
        if not p.eval_on_selector("#newBox", "e => e.open"):
            p.click("#newBox summary")
        p.fill("#newName", "Passkey album")
        p.click("#create")
        p.wait_for_selector("#recover:not(.hidden)", timeout=30000)
        p.click("#recDone")
        p.wait_for_selector("#openBox:not(.hidden)", timeout=30000)
        check("album made", p.text_content("#pageTitle") == "Passkey album")
        p.goto(AB + "/album/")
        p.wait_for_selector("#homeMsg")
        # 3) add a passkey (needs the current PIN)
        if not p.eval_on_selector("#pinCard", "e => e.open"):
            p.click("#pinCard summary")
        check("passkey section shows while a PIN is set", wait_until(lambda: p.is_visible("#pkAdd"), 10))
        p.click("#pkAdd")
        check("Add without the PIN asks for it", wait_until(lambda: "current PIN" in p.text_content("#pinMsg"), 5),
              p.text_content("#pinMsg"))
        p.fill("#pinOld", PIN)
        p.click("#pkAdd")
        check("passkey added", wait_until(lambda: "Passkey added" in p.text_content("#pinMsg"), 60), p.text_content("#pinMsg"))
        st = p.evaluate("() => fetch('/api/owner-pin', {cache: 'no-store'}).then(r => r.json())")
        check("server lists 1 passkey with no key or wrap in it", len(st.get("passkeys", [])) == 1
              and set(st["passkeys"][0]) == {"id", "label", "added", "last_used"}, st.get("passkeys"))
        reg = [d for u, d in posts if u.endswith("/api/owner-pin/passkey/register")]
        check("register sent clientExtensionResults {} (no PRF output)", len(reg) == 1
              and json.loads(reg[0])["credential"]["clientExtensionResults"] == {})
        check("no POST body mentions prf results", not any('"results"' in d or '"prf"' in d for _, d in posts))
        p.screenshot(path=str(out / "1-passkey-added.png"), full_page=True)

        # 4) look like another browser: drop this browser's own keys + remembered S, reload
        p.evaluate("() => new Promise(r => { const q = indexedDB.deleteDatabase('abyss-local'); q.onsuccess = q.onerror = q.onblocked = () => r(); })")
        p.goto(AB + "/album/")
        p.wait_for_selector("#homeMsg")
        check("locked after the wipe (OwnerPin not unlocked)", not p.evaluate("() => OwnerPin.unlocked()"))
        check("'Unlock with passkey' offered", wait_until(lambda: p.is_visible("#pinUnlockPk"), 15))
        p.screenshot(path=str(out / "2-locked-offers-passkey.png"), full_page=True)
        n0 = len(posts)
        p.click("#pinUnlockPk")
        check("one passkey tap unlocks", wait_until(lambda: p.evaluate("() => OwnerPin.unlocked()"), 30),
              p.text_content("#pinUnlockMsg"))
        check("album name shows again after the tap",
              wait_until(lambda: "Passkey album" in p.text_content("#albums"), 30), p.text_content("#albums"))
        check("unlock POSTs carry no PRF output", not any('"results"' in d or '"prf"' in d for _, d in posts[n0:]))
        p.screenshot(path=str(out / "3-unlocked-by-passkey.png"), full_page=True)

        # 5) a browser whose passkey gives no PRF: the try fails gently and the button hides for that browser
        c2 = br.new_context(viewport={"width": 390, "height": 844}, extra_http_headers={"X-Auth-Email": ADMIN})
        p2 = c2.new_page()
        p2.on("pageerror", lambda e: errors.append("p2 pageerror: %s" % e))
        authenticator(p2, prf=False)
        p2.goto(AB + "/album/")
        p2.wait_for_selector("#homeMsg")
        if wait_until(lambda: p2.is_visible("#pinUnlockPk"), 15):
            p2.click("#pinUnlockPk")
            wait_until(lambda: p2.text_content("#pinUnlockMsg") not in ("", "Waiting for your passkey..."), 30)
            check("no-PRF / unknown passkey browser: not unlocked, PIN still offered",
                  not p2.evaluate("() => OwnerPin.unlocked()") and p2.is_visible("#pinUnlockIn"),
                  p2.text_content("#pinUnlockMsg"))
        else:
            check("no-PRF browser: passkey button shown before its first try", False)
        c2.close()

        # 6) PIN change drops every passkey
        if not p.eval_on_selector("#pinCard", "e => e.open"):
            p.click("#pinCard summary")
        p.fill("#pinOld", PIN)
        p.fill("#pinNew", PIN2)
        p.fill("#pinNew2", PIN2)
        p.click("#pinSave")
        check("PIN changed", wait_until(lambda: "PIN changed" in p.text_content("#pinMsg"), 90), p.text_content("#pinMsg"))
        st = p.evaluate("() => fetch('/api/owner-pin', {cache: 'no-store'}).then(r => r.json())")
        check("PIN change dropped the passkey", st.get("passkeys") == [], st.get("passkeys"))
        p.goto(AB + "/album/")
        p.wait_for_selector("#homeMsg")
        check("no passkey button after the change", not wait_until(lambda: p.is_visible("#pinUnlockPk"), 5))
        check("no page errors", not [e for e in errors if "pageerror" in e or "Uncaught" in e], errors[:5])
        br.close()
finally:
    tunnel.terminate()
print("ALL PASS" if not fails else "%d FAIL" % fails)
sys.exit(1 if fails else 0)
