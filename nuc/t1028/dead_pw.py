#!/usr/bin/env python3
"""dead_pw.py (T1028, 2026-11-26): phone Chrome look at Abyss dead links in the abyss-links sandbox.

    ssh server@100.64.0.10 bash ~/sandbox/abyss-links/sb.sh up
    python dead_pw.py OUT_DIR        (own ssh tunnel to 127.0.0.1:18341)
Opens a made-up one-time link (/v/...) and a made-up album link (/a/...), checks the new text, the header,
no horizontal scroll at 375 px, no console errors, and saves a screenshot of each.
"""
import pathlib
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://127.0.0.1:18341"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "dead-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0


def check(name, ok, extra=""):
    """Print one PASS/FAIL line and count failures."""
    global fails
    print(("PASS " if ok else "FAIL ") + name + (("  [%s]" % extra) if extra else ""))
    fails += 0 if ok else 1


tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18341:127.0.0.1:18341", NUC])
time.sleep(3)
try:
    with sync_playwright() as pw:
        # installed Chrome, like test_share_pw.py: Playwright's own headless shell is not downloaded on this PC
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
        cases = [("one-time", "/v/AAAAAAAAAAAAAAAAAAAAAA#k=AAAA", True), ("album", "/a/AAAAAAAAAAAAAAA#k=AAAA", None)]
        for name, path, once in cases:
            ctx = b.new_context(viewport={"width": 375, "height": 812}, device_scale_factor=2, is_mobile=True)
            p = ctx.new_page(); errs = []
            p.on("pageerror", lambda e: errs.append(str(e)))
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.goto(AB + path)
            p.wait_for_selector("#void h1, #title", timeout=15000)
            time.sleep(1)
            txt = (p.text_content("body") or "").strip()
            h1 = p.text_content("h1") or ""
            check(name + ": says 'This link has ended'", h1.strip() == "This link has ended", h1)
            check(name + ": says what to do", "Ask the person who sent it for a new one." in txt, txt[:160])
            check(name + ": Abyss header kept", p.locator(".eyebrow").count() == 1)
            if once is True:
                check(name + ": adds 'Nobody can open it again.'", "Nobody can open it again." in txt)
            sw = p.evaluate("document.documentElement.scrollWidth")
            check(name + ": no sideways scroll at 375 px", sw <= 375, sw)
            # 404 for the made-up id is expected on the network; only script errors count here
            bad = [e for e in errs if "404" not in e and "410" not in e and "Failed to load resource" not in e]
            check(name + ": no page errors", not bad, bad[:2])
            p.screenshot(path=str(out / ("dead-%s.png" % name)), full_page=True)
            ctx.close()
        b.close()
finally:
    tunnel.terminate()
print("ALL PASS" if not fails else "%d FAIL" % fails)
sys.exit(1 if fails else 0)
