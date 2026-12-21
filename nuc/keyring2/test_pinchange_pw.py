#!/usr/bin/env python3
"""test_pinchange_pw.py - Abyss owner PIN: a PIN change cuts off a tab left open with the OLD PIN. 2026-12-04.
P2-SEC-abyss-owner-pin-pin-change-must. Runs on the PC against the keyring2 sandbox (127.0.0.1:18341 on the NUC):

    ssh server@100.64.0.10 bash ~/sandbox/keyring2/sb.sh up      (fresh copy of live Abyss, empty tmpfs data)
    python test_pinchange_pw.py OUT_DIR                             (own ssh tunnel)

Two phone-size Chrome contexts, same admin:
  A sets PIN1; B unlocks with PIN1 (B now holds the old stretched PIN + S in memory);
  A changes the PIN to PIN2 (B is NOT reloaded);
  B makes a new album -> it must get NO pwrap (before the fix it got one under the OLD PIN), and B shows locked;
  a fresh C: PIN1 refused, PIN2 unlocks, B's album has no wrap so C cannot open it by PIN (recovery code still works);
  B unlocks with PIN2 -> migrate gives the album a wrap that C can open.
OUTCOME (2026-12-04): against live (old) code the "B's new album has no pwrap" check FAILS (the hole); against the
patched copy every check passes. Last line "ALL PASS" or "SOME FAILED".
"""
import pathlib
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://127.0.0.1:18341"
ADMIN = "pw@example.test"
PIN1, PIN2 = "73195846", "50281937"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "pinchange-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0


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


tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18341:127.0.0.1:18341", NUC])
time.sleep(3)
console = []
try:
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
        phone = dict(pw.devices["Pixel 7"])
        phone.pop("default_browser_type", None)
        phone["viewport"] = {"width": 390, "height": 844}

        def ctx(name):
            c = br.new_context(color_scheme="dark", extra_http_headers={"X-Auth-Email": ADMIN}, **phone)
            p = c.new_page()
            p.on("pageerror", lambda e: console.append(f"{name}: pageerror: {e}"))
            p.on("console", lambda m: console.append(f"{name}: {m.text}") if m.type == "error" else None)
            p.goto(AB + "/album/")
            p.wait_for_selector("#homeMsg")
            p.wait_for_function("() => !!globalThis.OwnerPin")
            return c, p

        def card_save(p, old, new):
            if not p.eval_on_selector("#pinCard", "e => e.open"):
                p.click("#pinCard summary")
            if old:
                p.fill("#pinOld", old)
            p.fill("#pinNew", new)
            p.fill("#pinNew2", new)
            p.click("#pinSave")
            ok = wait_until(lambda: ("PIN set" in p.text_content("#pinMsg")) or ("PIN changed" in p.text_content("#pinMsg")), 60)
            return ok, p.text_content("#pinMsg")

        def albums(p):
            return p.evaluate("async () => (await (await fetch('/api/album/list', {cache: 'no-store'})).json()).albums")

        def make_album(p, name):
            p.goto(AB + "/album/")
            p.wait_for_selector("#homeMsg")
            if not p.eval_on_selector("#newBox", "e => e.open"):
                p.click("#newBox summary")
            p.fill("#newName", name)
            p.click("#create")
            p.wait_for_selector("#recover:not(.hidden)", timeout=30000)
            p.click("#recDone")
            p.wait_for_selector("#openBox:not(.hidden)", timeout=30000)

        unlock_js = "async pin => { try { await OwnerPin.unlock(pin); return 'ok'; } catch (e) { return e.message; } }"

        cA, pA = ctx("A")
        ok, m = card_save(pA, None, PIN1)
        check("A sets PIN1", ok, m)
        cB, pB = ctx("B")
        check("B unlocks with PIN1", pB.evaluate(unlock_js, PIN1) == "ok" and pB.evaluate("OwnerPin.unlocked()"))
        ok, m = card_save(pA, PIN1, PIN2)
        check("A changes the PIN to PIN2", ok, m)

        # B was never reloaded: the stale tab. A SPA re-navigation inside B reloads the page, so make the album
        # through the same page objects WITHOUT p.goto: open the create box in place.
        before = {a["id"] for a in albums(pB)}       # names are encrypted on the server: find the album by id diff
        pB.evaluate("() => { const b = document.querySelector('#newBox'); if (b) b.open = true; }")
        pB.fill("#newName", "made-in-stale-tab")
        pB.click("#create")
        pB.wait_for_selector("#recover:not(.hidden)", timeout=30000)
        pB.click("#recDone")
        time.sleep(2)
        rec = [a for a in albums(pB) if a["id"] not in before]
        check("stale tab B: its new album exists", len(rec) == 1, rec)
        check("stale tab B: the new album got NO pwrap under the old PIN", rec and not rec[0].get("pwrap"), rec)
        check("stale tab B: shows locked after asking the server", not pB.evaluate("OwnerPin.unlocked()"))
        pB.screenshot(path=str(out / "B-after-change.png"), full_page=True)

        cC, pC = ctx("C")
        r1 = pC.evaluate(unlock_js, PIN1)
        check("fresh C: the old PIN1 is refused", r1 != "ok", r1)
        check("fresh C: PIN2 unlocks", pC.evaluate(unlock_js, PIN2) == "ok")
        aid = rec[0]["id"] if rec else ""

        # B unlocks with the new PIN; migrate() (run by the page after unlock) adds the wrap.
        check("B unlocks with PIN2", pB.evaluate(unlock_js, PIN2) == "ok")
        n = pB.evaluate("async () => await OwnerPin.migrate(new Map())")
        rec2 = [a for a in albums(pB) if a.get("id") == aid]
        check("after B's PIN2 unlock the album has a pwrap", rec2 and rec2[0].get("pwrap"), (n, rec2))
        opened = pC.evaluate("async ([id]) => { const a = (await (await fetch('/api/album/' + id, {cache: 'no-store'})).json());"
                             " const k = await OwnerPin.open(id, a.pwrap); return !!k; }", [aid])
        check("C opens that album with PIN2 only", opened)
        for c in (cA, cB, cC):
            c.close()
        br.close()
finally:
    tunnel.terminate()
errs = [c for c in console if "pageerror" in c]
check("no page errors", not errs, errs[:3])
print("ALL PASS" if not fails else "SOME FAILED")
sys.exit(1 if fails else 0)
