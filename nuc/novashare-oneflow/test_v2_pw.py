"""test_v2_pw.py - browser proof for T1075 step 3: the /v2 page in real Chromium at phone size, against the NUC
sandbox (serve_v2.py) through `ssh -N -L 18975:127.0.0.1:18975 server@100.64.0.10`. Sandbox only.

    python test_v2_pw.py [OUT_DIR]

Checks: the page loads with no console error and no CSP / Trusted Types violation; the drop card shows; no
sideways scroll at 390 px; a small text file set on the picker goes sending -> filing -> a final card; the final
card never says "Filed" for a file the sandbox could not classify (no model there). Screenshots go to OUT_DIR.
"""
import pathlib
import sys
import tempfile

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:18975/v2"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="v2pw-"))
out.mkdir(parents=True, exist_ok=True)
fails = 0


def check(label, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + label, flush=True)
    fails += not ok


sample = out / "garden-notes-test.txt"
sample.write_text("T1075 sandbox test file. Not real data.\n" * 50)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="networkidle")
    pg.wait_for_selector(".drop h2", timeout=10000)
    check("drop card shows 'Send it here'", pg.inner_text(".drop h2") == "Send it here")
    sw = pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    check("no sideways scroll at 390 px", sw)
    pg.screenshot(path=str(out / "1-drop.png"), full_page=True)
    pg.set_input_files("#pick", str(sample))
    pg.wait_for_selector(".atom", timeout=10000)
    pg.screenshot(path=str(out / "2-working.png"), full_page=True)
    pg.wait_for_selector("button:has-text('Send something else')", timeout=120000)
    final = pg.inner_text("#stage")
    pg.screenshot(path=str(out / "3-final.png"), full_page=True)
    print("    final card: " + " | ".join(x for x in final.splitlines() if x.strip())[:300])
    check("final card reached and does not claim 'Filed in' for an unclassified file", "Filed in" not in final)
    # 2026-11-28 first run: the card showed the text "null" twice and route_file's log note (model UNREACHABLE..).
    check("no stray 'null' text and no server log words on the card",
          "null" not in final and "UNREACHABLE" not in final and "UNSORTED" not in final)
    check("no console error / CSP / Trusted Types violation", not errs)
    for e in errs[:5]:
        print("    " + e[:200])
    # T1075 step 4: the share step on the final card.
    check("final card asks 'Share it with someone?'", "Share it with someone?" in final)
    pg.click("button:has-text('No thanks')")
    check("'No thanks' removes the share box, focus on 'Send something else'",
          pg.locator(".share").count() == 0 and pg.evaluate("document.activeElement.textContent") == "Send something else")
    pg.click("button:has-text('Send something else')")
    check("'Send something else' returns to the drop card", pg.inner_text(".drop h2") == "Send it here")
    pg.set_input_files("#pick", str(sample))
    pg.wait_for_selector("button:has-text('Choose who')", timeout=120000)
    pg.click("button:has-text('Choose who')")
    pg.wait_for_url("**/relay/share?k=v2-*", timeout=15000)
    rec = pg.evaluate("""() => new Promise(ok => { const q = indexedDB.open('novashare-pick', 1);
      q.onsuccess = () => { const g = q.result.transaction('pending').objectStore('pending')
        .get(new URLSearchParams(location.search).get('k'));
        g.onsuccess = () => ok(g.result ? {n: g.result.files.length, name: g.result.files[0].name,
                                           size: g.result.files[0].blob.size} : null); }; })""")
    check("'Choose who' opens /relay/share with the same file kept on the phone",
          bool(rec) and rec["n"] == 1 and rec["name"] == sample.name and rec["size"] == sample.stat().st_size)
    pg.wait_for_load_state("networkidle")
    pg.screenshot(path=str(out / "4-picker.png"), full_page=True)
    pick = pg.inner_text("body")
    print("    picker: " + " | ".join(x for x in pick.splitlines() if x.strip())[:300])
    check("picker page shows the shared file", sample.name in pick)
    check("still no console error / CSP / Trusted Types violation", not errs)
    for e in errs[:5]:
        print("    " + e[:200])
    b.close()

print(("ALL PASS" if not fails else f"{fails} FAILED") + f"  screenshots: {out}")
sys.exit(1 if fails else 0)
