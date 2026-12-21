"""test_collapse_pw.py - 11-26 /new share list folds up (sandbox abyss-shares, 127.0.0.1:18347 through a tunnel)."""
import io
import os
import pathlib
import subprocess
import sys
import time

from PIL import Image
from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://127.0.0.1:18347"
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
fails = 0


def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra else ""), flush=True)


def photo():
    b = io.BytesIO(); Image.new("RGB", (320, 200), (200, 60, 30)).save(b, "JPEG"); return b.getvalue() + os.urandom(500)


tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18347:127.0.0.1:18347", NUC])
time.sleep(3)
errors = []
try:
    with sync_playwright() as pw:
        for eng, opts in (("chromium", {"channel": "chrome"}), ("webkit", {})):
            b = getattr(pw, eng).launch(headless=True, **opts)
            c = b.new_context(viewport={"width": 390, "height": 844}, color_scheme="dark",
                              extra_http_headers={"X-Auth-Email": "pw@example.test"})
            jp = c.new_page(); jp.on("dialog", lambda d: d.accept()); jp.on("pageerror", lambda e: errors.append(str(e)))
            if eng == "chromium":
                for name, label in (("many.jpg", "Ana"), ("one.jpg", "Solo")):
                    jp.goto(AB + "/new")
                    jp.set_input_files("#file", files=[{"name": name, "mimeType": "image/jpeg", "buffer": photo()}])
                    jp.click("#linkType button:has-text('Shareable')"); jp.fill("#to", label); jp.click("#go")
                    jp.wait_for_selector("#done:not(.hidden)", timeout=60000)
                jp.goto(AB + "/new"); jp.wait_for_selector("#sharesList > li")
                many = jp.locator("#sharesList > li:has-text('many.jpg')").first
                for who in ("Ben", "Cy"):
                    many.locator("button:has-text('New link for someone else')").click()
                    many.locator("input[aria-label='Who the new link is for']").fill(who)
                    many.locator("button:has-text('Make the link')").click()
                    jp.wait_for_timeout(2500)
                    jp.goto(AB + "/new"); jp.wait_for_selector("#sharesList > li")
                    many = jp.locator("#sharesList > li:has-text('many.jpg')").first
            jp.goto(AB + "/new"); jp.wait_for_selector("#sharesList > li")
            # webkit = a second browser without the owner key: names do not decrypt, so pick rows by the badge
            many = jp.locator("#sharesList > li:has(.badge)").first
            one = jp.locator("#sharesList > li:not(:has(.badge))").first
            det = many.locator("details.sgroup")
            n = 3 if eng == "chromium" else 2
            check(f"{eng}: closed by default, links hidden", det.get_attribute("open") is None
                  and not many.locator("ul.slinks li").first.is_visible())
            check(f"{eng}: summary says 3 links with a {n} live badge", "3 links" in det.locator("summary").inner_text()
                  and det.locator(".badge").inner_text() == f"{n} live", det.locator("summary").inner_text())
            check(f"{eng}: a one-link share says 1 link, no badge",
                  "1 link" in one.locator("summary").inner_text() and one.locator(".badge").count() == 0)
            h = det.locator("summary").bounding_box()["height"]
            check(f"{eng}: summary is a 44px+ touch target", h >= 44, h)
            jp.screenshot(path=str(out / f"{eng}-closed.png"), full_page=True)
            det.locator("summary").click()
            check(f"{eng}: click opens it, 3 rows visible", det.get_attribute("open") is not None
                  and many.locator("ul.slinks li:visible").count() == 3)
            jp.screenshot(path=str(out / f"{eng}-open.png"), full_page=True)
            if eng == "chromium":
                many.locator("button[aria-label='Revoke the link for Cy']").click()
                jp.wait_for_timeout(2500)
                many = jp.locator("#sharesList > li:has-text('many.jpg')").first
                det = many.locator("details.sgroup")
                check("after Revoke the list reloads and stays open, badge 2 live",
                      det.get_attribute("open") is not None and det.locator(".badge").inner_text() == "2 live",
                      det.locator(".badge").inner_text())
                det.locator("summary").press("Enter")
                check("keyboard Enter folds it again", det.get_attribute("open") is None)
            b.close()
finally:
    tunnel.terminate()
check("no page errors", not errors, errors[:3])
print("ALL PASS" if not fails else f"{fails} FAILED")
