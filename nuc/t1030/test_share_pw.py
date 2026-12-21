#!/usr/bin/env python3
"""test_share_pw.py - Abyss SHAREABLE links in real Chrome (Playwright), 2026-11-24. Runs on the PC against the SANDBOX.

    ssh server@100.64.0.10 bash ~/sandbox/abyss-links/sb.sh up
    python test_share_pw.py OUT_DIR          (opens its own ssh tunnel for 18341)

Admin context = Jason's browser (sends X-Auth-Email; the sandbox Caddy adds the proxy secret). Recipient contexts send
nothing. Checks: /new "Link type: Shareable" makes a link (end date default 7 days); the recipient opens it 3 times and
each Download is the original byte for byte; Jason's list shows 3 views and the last view; "New link for someone else"
makes a second link (PIN); 5 wrong PINs lock that link; revoke a third link: it shows nothing, Ana's still opens; a
share with an end date ~3 minutes ahead opens before and shows nothing after, and the sweep deleted its ciphertext;
a one-time link still burns; the server store has no plaintext; no page errors. Screenshots in OUT_DIR.
"""
import io
import os
import pathlib
import subprocess
import sys
import time
import datetime as dt

from PIL import Image
from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://127.0.0.1:18341"
ADMIN = "pw@example.test"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "share-shots")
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
        time.sleep(0.25)
    return False


def nuc(cmd):
    return subprocess.run(["ssh", "-o", "BatchMode=yes", NUC, cmd], capture_output=True, text=True, timeout=120).stdout


def photo(rgb, extra):
    """A JPEG with random trailing bytes: a re-draw would change it, so byte-for-byte proves the ORIGINAL came back."""
    b = io.BytesIO()
    Image.new("RGB", (640, 420), rgb).save(b, "JPEG", quality=90)
    return b.getvalue() + b"PW-SHARE-PLAINTEXT" + extra


ORIG = photo((200, 60, 30), os.urandom(3000))
SHORT = photo((30, 60, 200), os.urandom(3000))
ONE = photo((30, 200, 60), os.urandom(100))

tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18341:127.0.0.1:18341", NUC])
time.sleep(3)
errors = []
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])

        def ctx(admin):
            c = b.new_context(viewport={"width": 1000, "height": 900}, color_scheme="dark", accept_downloads=True,
                              extra_http_headers={"X-Auth-Email": ADMIN} if admin else {})
            c.on("page", lambda pg: pg.on("pageerror", lambda e: errors.append(str(e))))
            return c

        jc = ctx(True)
        jp = jc.new_page()
        jp.on("dialog", lambda d: d.accept())   # 11-24: Revoke now asks "Revoke the link for X?" (audit UI High 4); Playwright dismisses unanswered dialogs
        jp.on("pageerror", lambda e: errors.append(str(e)))

        def make_share(data, name, label, pin="", end_local=None):
            jp.goto(AB + "/new")
            jp.set_input_files("#file", files=[{"name": name, "mimeType": "image/jpeg", "buffer": data}])
            jp.click("#linkType button:has-text('Shareable')")
            jp.fill("#to", label)
            if pin:
                jp.fill("#pin", pin)
            if end_local:
                open_more(jp); jp.fill("#endAt", end_local)
            jp.click("#go")
            jp.wait_for_selector("#done:not(.hidden)", timeout=60000)
            return jp.input_value("#out")

        # ---------------------------------------------------------------- make a shareable link on /new
        jp.goto(AB + "/new")
        jp.click("#linkType button:has-text('Shareable')")
        check("Shareable shows the end share date (default 7 days) and hides the one-time choices",
              (open_more(jp) or True) and jp.is_visible("#endAt") and not jp.is_visible("#hold")
              and jp.get_attribute("#endPick button:has-text('7 days')", "aria-pressed") == "true")
        jp.screenshot(path=str(out / "01-new-shareable.png"), full_page=True)
        link = make_share(ORIG, "red beach.jpg", "Ana")
        check("a shareable link is made (/a/<token>#k=...)", "/a/" in link and "#k=" in link, link[:40])
        jp.screenshot(path=str(out / "02-done.png"), full_page=True)

        # ---------------------------------------------------------------- recipient: opens 3 times, Download byte-exact
        rc = ctx(False)
        got = []
        for i in range(3):
            p = rc.new_page()
            p.goto(link)
            p.click("#open")
            p.wait_for_selector("#shared img", timeout=20000)
            with p.expect_download() as dl:
                p.click("#dl")
            d = dl.value
            got.append((d.suggested_filename, open(d.path(), "rb").read()))
            if i == 0:
                p.screenshot(path=str(out / "03-recipient-view.png"), full_page=True)
            p.close()
        check("opens 3 times, each Download is the original byte for byte", all(x[1] == ORIG for x in got),
              [len(x[1]) for x in got])
        check("the Download keeps the file name", all(x[0] == "red beach.jpg" for x in got), got[0][0])

        # ---------------------------------------------------------------- Jason's list: views + last view
        jp.goto(AB + "/new")
        jp.wait_for_selector("#sharesList li", timeout=15000)
        txt = jp.locator("#sharesList > li").first.text_content()
        check("Jason's list shows the file name, Ana live, 3 views and the last view",
              "red beach.jpg" in txt and "Ana · live" in txt and "3 views, last" in txt, txt[:200])
        jp.screenshot(path=str(out / "04-list.png"), full_page=True)

        # ---------------------------------------------------------------- a second link (PIN) from the list
        def new_link(label, pin=""):
            jp.locator("#sharesList > li:has-text('red beach.jpg')").first.locator("button:has-text('New link for someone else')").click()
            f = jp.locator("#sharesList .sform").last
            f.locator("input[type=text]").first.fill(label)
            if pin:
                f.locator("input[type=password]").fill(pin)
            f.locator("button:has-text('Make the link')").click()
            wait_until(lambda: f.locator("input[readonly]").input_value().startswith("http"), 20)
            return f.locator("input[readonly]").input_value()

        link_ben = new_link("Ben", "482913")
        check("New link for someone else -> a second link", "/a/" in link_ben and link_ben != link)
        p = rc.new_page()
        p.goto(link_ben)
        p.wait_for_selector("#pinBox:not(.hidden)")
        p.fill("#pin", "482913")
        p.click("#unlock")
        p.wait_for_selector("#shared img", timeout=30000)
        with p.expect_download() as dl:
            p.click("#dl")
        check("Ben's PIN link opens with the right PIN and downloads the original", open(dl.value.path(), "rb").read() == ORIG)
        p.close()
        p = rc.new_page()
        p.goto(link_ben)
        msgs = []
        for i in range(5):
            p.fill("#pin", "000000")
            p.click("#unlock")
            wait_until(lambda: not p.is_disabled("#unlock") or "Too many" in p.text_content("#title"), 30)
            msgs.append((p.text_content("#pinMsg") or "") + "|" + (p.text_content("#title") or ""))
        check("5 wrong PINs lock the link", "Too many wrong PINs" in msgs[-1] and "4 tries left" in msgs[0], msgs)
        p.screenshot(path=str(out / "05-pin-locked.png"), full_page=True)
        p.close()
        p = rc.new_page()             # a new page: the same URL in the same tab is only a #hash change
        p.goto(link_ben)
        check("the locked link shows nothing afterwards", wait_until(lambda: "This link has ended" in p.text_content("body"), 15))
        p.close()

        # ---------------------------------------------------------------- revoke one link, another still works
        jp.goto(AB + "/new")
        jp.wait_for_selector("#sharesList li")
        link_cy = new_link("Cy")
        jp.goto(AB + "/new")
        jp.wait_for_selector("#sharesList li")
        # T1028 (2026-11-26): since commit 2226740 each share's link list is a closed <details class="sgroup">,
        # so the Revoke button was hidden and this click timed out after 30 s. Open the groups first.
        jp.eval_on_selector_all("#sharesList details.sgroup", "els => els.forEach(e => { e.open = true; })")
        jp.click("#sharesList button[aria-label='Revoke the link for Cy']")
        wait_until(lambda: "Cy · revoked" in jp.text_content("#sharesList"), 15)
        check("Jason's list shows Cy revoked and Ben locked", "Cy · revoked" in jp.text_content("#sharesList")
              and "Ben · locked" in jp.text_content("#sharesList"))
        p = rc.new_page()
        p.goto(link_cy)
        check("Cy's revoked link shows nothing", wait_until(lambda: "This link has ended" in p.text_content("body"), 15))
        p.goto(link)
        p.click("#open")
        check("Ana's link still opens after Cy's revoke", p.wait_for_selector("#shared img", timeout=20000) is not None)
        p.close()

        # ---------------------------------------------------------------- end share date stops it; sweep deletes the ciphertext
        end = dt.datetime.now() + dt.timedelta(minutes=4)
        end = end.replace(second=0, microsecond=0)
        link_short = make_share(SHORT, "blue short.jpg", "Pat", end_local=end.strftime("%Y-%m-%dT%H:%M"))
        rows = jp.request.get(AB + "/api/share/list").json()["shares"]
        sid = next(r["id"] for r in rows if r["links"] and r["links"][0]["label"] == "Pat")
        p = rc.new_page()
        p.goto(link_short)
        p.click("#open")
        p.wait_for_selector("#shared img", timeout=20000)
        with p.expect_download() as dl:
            p.click("#dl")
        check("the short share opens before its end date", open(dl.value.path(), "rb").read() == SHORT)
        before = nuc("ls ~/sandbox/abyss-links/run/data/albums/%s" % sid).split()
        check("its ciphertext is on the server before the end date", any(x.startswith("i-") for x in before), before)
        while dt.datetime.now() < end + dt.timedelta(seconds=15):
            time.sleep(5)
        p.close()
        p = rc.new_page()             # a new page: the same URL in the same tab is only a #hash change
        p.goto(link_short)
        check("after the end date the link shows nothing", wait_until(lambda: "This link has ended" in p.text_content("body"), 15))
        after = nuc("ls ~/sandbox/abyss-links/run/data/albums/%s" % sid).split()
        check("the sweep deleted the ciphertext at the end date", after and not any(x.startswith("i-") for x in after), after)
        p.close()
        jp.goto(AB + "/new")
        jp.wait_for_selector("#sharesList li")
        check("Jason's list says the short share ended and its file is deleted",
              "the file is deleted" in jp.text_content("#sharesList li:has-text('Pat')"))

        # ---------------------------------------------------------------- one-time links unchanged: still burn
        jp.goto(AB + "/new")
        jp.set_input_files("#file", files=[{"name": "one.jpg", "mimeType": "image/jpeg", "buffer": ONE}])
        jp.fill("#to", "Old way")
        jp.click("#go")
        jp.wait_for_selector("#done:not(.hidden)", timeout=60000)
        one = jp.input_value("#out")
        oid = one.split("/v/")[1].split("#")[0]
        check("One-time is still the default link type", "/v/" in one)
        p = rc.new_page()
        p.goto(one)
        p.click("#open")
        p.wait_for_selector("#stage:not(.hidden)", timeout=15000)
        time.sleep(1.8)
        vp = p.viewport_size
        p.mouse.move(vp["width"] / 2, vp["height"] / 2)
        p.mouse.down()
        p.wait_for_selector("#void", timeout=30000)
        p.mouse.up()
        p.close()
        check("the one-time link burns after its one view (410)", rc.request.get(AB + "/api/items/" + oid).status == 410)

        # ---------------------------------------------------------------- store + alerts
        blob = nuc("cd ~/sandbox/abyss-links/run/data && grep -rlaE 'PW-SHARE-PLAINTEXT|red beach|blue short' . | wc -l").strip()
        check("the server store has no plaintext and no file name", blob == "0", blob)
        al = nuc("docker exec abysslinks-sb-abyss-1 cat /alerts/abyss.alert")
        check("an email line per view (Ana opened >= 4, shareable)", al.count("link for Ana was opened (shareable") >= 4, al[-300:])
        check("alert lines for the PIN lock and the revoke", "was burned: too many wrong PINs (5 in a row" in al and "link for Cy was revoked" in al)
        check("no page errors", not errors, errors[:3])
        b.close()
finally:
    tunnel.terminate()
print("ALL PASS" if not fails else "%d FAILED" % fails)
sys.exit(1 if fails else 0)
