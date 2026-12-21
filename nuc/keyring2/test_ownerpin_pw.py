#!/usr/bin/env python3
"""test_ownerpin_pw.py - Abyss owner PIN + links, phone-size Chrome (390x844, Pixel-like UA, touch), 2026-11-24.
Runs on the PC against the sandbox (ssh server@100.64.0.10 bash ~/sandbox/keyring2/sb.sh up).

    python test_ownerpin_pw.py OUT_DIR       (own ssh tunnel to 127.0.0.1:18341)

Every context forces window.opener = null and disables window.open (the Android case that broke the keyring).
(A) NO owner PIN: browser 1 makes album 1, adds a file, makes a link with NO name and NO PIN; a private context opens
    it straight to View (no PIN screen); browser 2 opens album 1 with its recovery code.
(B) owner PIN: browser 1 sets it (album 1 gets a PIN wrap), makes album 2; a fresh browser 3 unlocks BOTH with the
    PIN only; /shares: new item + version + link on browser 1, browser 3 unlocks it with the PIN.
/new: a share-drive-like PDF, Shareable, 7 days default, empty name + empty PIN -> a link; "No end date" -> a link
    that opens with no PIN screen; a one-time link with an empty name; a click with no file says why in words.
Remove (T1024, 2026-11-26): empty Current PIN -> words, nothing sent; wrong one -> "4 tries left", PIN kept;
    right one -> "PIN removed." and the server says set=false; then the PIN is set again for the lockout block.
Last: 5 wrong owner PINs lock it (429) and the alert line is in the sandbox alert file; the right PIN is refused then.
"""
import io
import pathlib
import subprocess
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://127.0.0.1:18341"
ADMIN = "pw@example.test"
PIN = "73195846"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "ownerpin-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0
NOOPENER = """(() => { try { Object.defineProperty(window, 'opener', {get: () => null, configurable: false}); } catch (e) {}
  window.open = function () { window.__popupTried = (window.__popupTried || 0) + 1; return null; }; })();"""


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


GUIDE = {"name": "novashare-guide.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4\n" + b"GUIDE " * 200 + b"\n%%EOF"}
tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18341:127.0.0.1:18341", NUC])
time.sleep(3)
console = []
try:
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
        phone = dict(pw.devices["Pixel 7"])
        phone.pop("default_browser_type", None)
        phone["viewport"] = {"width": 390, "height": 844}

        def ctx(name, admin=True):
            c = br.new_context(color_scheme="dark", extra_http_headers={"X-Auth-Email": ADMIN} if admin else {}, **phone)
            c.add_init_script(NOOPENER)
            p = c.new_page()
            p.on("pageerror", lambda e: console.append(f"{name}: pageerror: {e}"))
            p.on("console", lambda m: console.append(f"{name}: {m.text}") if m.type == "error" else None)
            return c, p

        def msgs(p):
            return " | ".join(p.eval_on_selector_all(".msg", "els => els.map(e => e.id + ': ' + e.textContent).filter(t => !t.endsWith(': '))"))

        def make_album(p, name):
            p.goto(AB + "/album/")
            p.wait_for_selector("#homeMsg")
            if not p.eval_on_selector("#newBox", "e => e.open"):  # T1027: opens itself on an empty list
                p.click("#newBox summary")
            p.fill("#newName", name)
            p.click("#create")
            p.wait_for_selector("#recover:not(.hidden)", timeout=30000)
            code = p.text_content("#recCode")
            p.click("#recDone")
            p.wait_for_selector("#openBox:not(.hidden)", timeout=30000)
            return code, p.url.split("#")[-1]

        def link_no_name_no_pin(p, until_kind=None):
            if until_kind:
                p.click("#gkind button:has-text('%s')" % until_kind)
            p.fill("#glabel", "")
            p.fill("#gpin", "")
            p.click("#gmake")
            ok = wait_until(lambda: "#k=" in (p.input_value("#gurl") or ""), 40)
            return p.input_value("#gurl") if ok else ""

        def opens_without_pin(url):
            c, p = ctx("recipient", admin=False)
            p.goto(url)
            ok = wait_until(lambda: p.is_visible("#open"), 30)
            pin_screen = p.is_visible("#pinBox")
            p.screenshot(path=str(out / ("recipient-%d.png" % int(time.time() * 1000))))
            c.close()
            return ok and not pin_screen

        # ================= (A) no owner PIN
        c1, p1 = ctx("browser1")
        p1.goto(AB + "/album/")
        p1.wait_for_selector("#homeMsg")
        # T1027: empty page = the create box, open, first; the PIN is one closed row at the end; one PIN button.
        check("A: empty page opens the create box (no click needed)",
              wait_until(lambda: p1.eval_on_selector("#newBox", "e => e.open"), 10) and p1.is_visible("#newName"))
        check("A: order is lockbar, create box, list, PIN row", p1.evaluate(
              "[...document.querySelectorAll('#home > *')].map(e => e.id).filter(Boolean).join(',')")
              .startswith("lockbar,newBox,albums,homeMsg,pinCard"),
              p1.evaluate("[...document.querySelectorAll('#home > *')].map(e => e.id).join(',')"))
        check("A: no keyring button, no extra Owner PIN button, the PIN row is closed on load",
              not p1.is_visible("#unlock") and p1.locator("#pinOpen").count() == 0
              and wait_until(lambda: p1.is_visible("#pinCard summary"), 10)
              and not p1.eval_on_selector("#pinCard", "e => e.open") and not p1.is_visible("#pinSkip"))
        check("A: empty list says No albums yet (no 'Make one below')",
              wait_until(lambda: p1.text_content("#homeMsg") == "No albums yet.", 10), p1.text_content("#homeMsg"))
        p1.screenshot(path=str(out / "A-empty-album-page.png"), full_page=True)
        p1.click("#pinCard summary")
        check("A: the PIN row opens from its summary (Set PIN inside)",
              wait_until(lambda: p1.is_visible("#pinSave"), 5) and p1.is_visible("#pinSkip"))
        p1.click("#pinSkip")
        check("A: Not now folds the PIN row back to one line",
              not p1.eval_on_selector("#pinCard", "e => e.open") and p1.is_visible("#pinCard summary"))
        code1, a1 = make_album(p1, "Album one")
        check("A: album 1 made and open on browser 1 (no PIN, no popup)", p1.text_content("#pageTitle") == "Album one")
        check("A: says it opens on this browser + recovery code", "browser" in p1.text_content("#keysText"), p1.text_content("#keysText"))
        p1.set_input_files("#file", [png((200, 40, 40), "red")])
        check("A: file added", wait_until(lambda: p1.locator("#sheet .shot").count() == 1, 60), msgs(p1))
        url1 = link_no_name_no_pin(p1)
        check("A: album link made with NO name and NO PIN", "#k=" in url1, msgs(p1))
        check("A: the link row says Anyone with the link", "Anyone with the link" in p1.text_content("#grants"))
        check("A: private context opens it straight to View (no PIN screen)", opens_without_pin(url1))
        p1.goto("about:blank")
        p1.goto(AB + "/album/")
        p1.wait_for_selector("#albums li", timeout=30000)
        check("A: browser 1 after a reload still opens album 1 (its own key store)",
              wait_until(lambda: "Album one" in p1.text_content("#albums"), 20), p1.text_content("#albums"))
        c2, p2 = ctx("browser2")
        p2.goto(AB + "/album/#" + a1)
        p2.wait_for_selector("#recIn", state="visible", timeout=30000)
        check("A: browser 2 sees no PIN row (no PIN set) and the recovery field", not p2.is_visible("#pinUnlock2"))
        p2.fill("#recIn", code1)
        p2.click("#recUse")
        check("A: browser 2 opens album 1 with the recovery code", wait_until(lambda: p2.is_visible("#openBox"), 30)
              and p2.text_content("#pageTitle") == "Album one", msgs(p2))
        p2.screenshot(path=str(out / "A-browser2-recovery.png"), full_page=True)

        # ================= (B) owner PIN
        p1.goto(AB + "/album/")
        p1.wait_for_selector("#albums li", timeout=30000)
        p1.click("#pinCard summary")                     # T1027: was the extra #pinOpen button
        p1.wait_for_selector("#pinCard[open]")
        p1.fill("#pinNew", PIN)
        p1.fill("#pinNew2", PIN)
        p1.click("#pinSave")
        check("B: PIN set on browser 1, album 1 re-wrapped with it",
              wait_until(lambda: "PIN set." in p1.text_content("#pinMsg"), 60), p1.text_content("#pinMsg"))
        p1.screenshot(path=str(out / "B-pin-set.png"), full_page=True)
        code2, a2 = make_album(p1, "Album two")
        check("B: album 2 made; it opens with the PIN", "owner PIN" in p1.text_content("#keysText"), p1.text_content("#keysText"))
        # /shares on browser 1: new item + version + link
        p1.goto(AB + "/shares")
        p1.wait_for_selector("#homeMsg")
        check("B: empty /shares opens its create box too",
              wait_until(lambda: p1.eval_on_selector("#newBox", "e => e.open"), 10))
        p1.screenshot(path=str(out / "B-empty-shares-page.png"), full_page=True)
        if not p1.eval_on_selector("#newBox", "e => e.open"):
            p1.click("#newBox summary")
        p1.fill("#newName", "pin-guide")
        p1.click("#create")
        p1.wait_for_selector("#recover:not(.hidden)", timeout=30000)
        p1.click("#recDone")
        p1.wait_for_selector("#openBox:not(.hidden)", timeout=30000)
        check("B: shares item opens with the PIN too", "owner PIN" in p1.text_content("#keysText"), p1.text_content("#keysText"))
        p1.set_input_files("#file", GUIDE)
        check("B: shares version added", wait_until(lambda: "New version added" in p1.text_content("#addMsg"), 60), msgs(p1))
        p1.fill("#glabel", "")
        p1.click("#gmake")
        check("B: shares link with no name and no PIN", wait_until(lambda: "#k=" in (p1.input_value("#gurl") or ""), 40), msgs(p1))
        surl = p1.input_value("#gurl")
        check("B: shares link opens with no PIN screen", opens_without_pin(surl))

        c3, p3 = ctx("browser3")
        p3.goto(AB + "/album/")
        p3.wait_for_selector("#albums li", timeout=30000)
        check("B: fresh browser 3 shows the PIN unlock row", wait_until(lambda: p3.is_visible("#pinUnlockIn"), 15), msgs(p3))
        p3.fill("#pinUnlockIn", PIN)
        p3.click("#pinUnlockGo")
        check("B: browser 3 unlocks BOTH albums with the PIN only",
              wait_until(lambda: "Album one" in p3.text_content("#albums") and "Album two" in p3.text_content("#albums"), 60),
              p3.text_content("#albums") + " " + msgs(p3))
        p3.screenshot(path=str(out / "B-browser3-pin.png"), full_page=True)
        p3.click("#albums li button:has-text('Album one')")
        p3.wait_for_selector("#openBox:not(.hidden)", timeout=30000)
        url3 = link_no_name_no_pin(p3)
        check("B: browser 3 makes a link on album 1", "#k=" in url3, msgs(p3))
        p3.goto(AB + "/shares")
        p3.wait_for_selector("#items li", timeout=30000)
        time.sleep(1)
        if p3.is_visible("#pinUnlockIn"):                 # browser 3 remembers the PIN it typed on /album/
            p3.fill("#pinUnlockIn", PIN)
            p3.click("#pinUnlockGo")
        check("B: browser 3 opens the shares item with the PIN (typed once on this browser)", wait_until(lambda: not p3.locator("#items li button.locked").count(), 60), msgs(p3))

        # ================= /new
        p1.goto(AB + "/new")
        p1.wait_for_selector("#linkType button")
        p1.click("#go")
        check("/new: a click with no file says why in words (never a silent grey button)",
              wait_until(lambda: "Pick a file first" in p1.text_content("#msg"), 5), p1.text_content("#msg"))
        p1.set_input_files("#file", GUIDE)
        p1.click("#linkType button:has-text('Shareable')")
        check("/new: Shareable defaults to 7 days", p1.get_attribute("#endPick button:has-text('7 days')", "aria-pressed") == "true")
        p1.fill("#to", "")
        p1.fill("#pin", "")
        check("/new: the Make button is enabled with no name and no PIN", p1.is_enabled("#go"))
        p1.click("#go")
        ok = wait_until(lambda: "#k=" in (p1.input_value("#out") or ""), 60)
        check("/new: shareable 7-day link made with no name and no PIN", ok, p1.text_content("#msg"))
        p1.screenshot(path=str(out / "new-share.png"), full_page=True)
        check("/new: shareable link opens with no PIN screen", ok and opens_without_pin(p1.input_value("#out")))
        p1.goto(AB + "/new")
        p1.wait_for_selector("#linkType button")
        p1.set_input_files("#file", GUIDE)
        p1.click("#linkType button:has-text('Shareable')")
        p1.click("#endPick button:has-text('No end date')")
        check("/new: No end date empties the date and says so", p1.input_value("#endAt") == ""
              and "until you revoke it" in p1.text_content("#endMsg") and "until you revoke it" in p1.text_content("#honest"))
        p1.click("#go")
        ok = wait_until(lambda: "#k=" in (p1.input_value("#out") or ""), 60)
        check("/new: No end date link made, note says until you revoke it", ok and "revoke" in p1.text_content("#note"), p1.text_content("#note"))
        check("/new: No end date link opens with no PIN screen", ok and opens_without_pin(p1.input_value("#out")))
        p1.goto(AB + "/new")
        p1.wait_for_selector("#linkType button")
        p1.set_input_files("#file", GUIDE)
        p1.fill("#to", "")
        p1.click("#go")
        ok = wait_until(lambda: "#k=" in (p1.input_value("#out") or ""), 60)
        check("/new: one-time link with no name and no PIN", ok, p1.text_content("#msg"))
        check("/new: one-time link opens with no PIN screen", ok and opens_without_pin(p1.input_value("#out")))

        # ================= Remove the PIN (T1024, 2026-11-26): needs the current PIN, wrong tries count, then set it again
        # so the lockout block below still has a PIN. A right PIN clears the wrong-try list, so "4 tries left" below holds.
        p1.goto(AB + "/album/")
        p1.wait_for_selector("#albums li", timeout=30000)
        p1.click("#pinCard summary")                     # T1027: was the extra #pinOpen button
        p1.wait_for_selector("#pinCard[open]")
        p1.on("dialog", lambda d: d.accept())            # the "Remove the PIN?" confirm()
        p1.fill("#pinOld", "")
        p1.click("#pinForget")
        check("Remove: empty Current PIN says so in words, nothing sent",
              wait_until(lambda: "Type your current PIN above" in p1.text_content("#pinMsg"), 5), p1.text_content("#pinMsg"))
        p1.fill("#pinOld", "11111111")
        p1.click("#pinForget")
        check("Remove: wrong current PIN refused and counted (4 tries left)",
              wait_until(lambda: "4 tries left" in p1.text_content("#pinMsg"), 30), p1.text_content("#pinMsg"))
        st = p1.evaluate("fetch('/api/owner-pin').then(r => r.json())")
        check("Remove: after the wrong try the PIN is still set", bool(st.get("set")), st)
        p1.fill("#pinOld", PIN)
        p1.click("#pinForget")
        check("Remove: right current PIN removes it",
              wait_until(lambda: "PIN removed." in p1.text_content("#pinMsg"), 60), p1.text_content("#pinMsg"))
        st = p1.evaluate("fetch('/api/owner-pin').then(r => r.json())")
        check("Remove: server says no PIN now", not st.get("set"), st)
        p1.screenshot(path=str(out / "remove-pin.png"), full_page=True)
        p1.fill("#pinNew", PIN)
        p1.fill("#pinNew2", PIN)
        p1.click("#pinSave")
        check("Remove: PIN set again for the lockout test",
              wait_until(lambda: "PIN set." in p1.text_content("#pinMsg"), 60), p1.text_content("#pinMsg"))

        # ================= lockout last (it locks the PIN for 15 minutes)
        c4, p4 = ctx("browser4")
        p4.goto(AB + "/album/")
        p4.wait_for_selector("#pinUnlockIn", state="visible", timeout=30000)
        seen = []
        for i in range(5):
            p4.fill("#pinUnlockIn", "11111111")
            p4.click("#pinUnlockGo")
            wait_until(lambda: "Checking" not in p4.text_content("#pinUnlockMsg"), 30)
            seen.append(p4.text_content("#pinUnlockMsg"))
        check("5 wrong PINs: tries count down, then locked", "4 tries left" in seen[0] and "Locked for 15 minutes" in seen[4], seen)
        p4.fill("#pinUnlockIn", PIN)
        p4.click("#pinUnlockGo")
        wait_until(lambda: "Checking" not in p4.text_content("#pinUnlockMsg"), 30)
        check("the right PIN is refused during the lockout", "Too many wrong PINs" in p4.text_content("#pinUnlockMsg"), p4.text_content("#pinUnlockMsg"))
        al = subprocess.run(["ssh", NUC, "docker exec keyring2-sb-abyss-1 cat /alerts/abyss.alert"], capture_output=True, text=True).stdout
        check("the lockout alert line was written", "owner PIN locked for 15 minutes" in al and PIN not in al, al[-200:])
        tried = [p.evaluate("window.__popupTried || 0") for p in (p1, p2, p3, p4) if not p.is_closed()]
        check("no page ever tried window.open", not any(tried), tried)
        br.close()
finally:
    tunnel.terminate()
    errs = [x for x in console if "pageerror" in x or "error" in x.lower()]
    print("console errors:", len(errs))
    for x in errs[:12]:
        print("   ", x[:220])
print("ALL PASS" if not fails else "SOME FAILED (%d)" % fails, flush=True)
sys.exit(1 if fails else 0)
