"""e2e_direct.py (2026-12-21): signed-in Abyss /new -> Direct share of a canary file -> open the link in a
signed-out browser -> bytes equal -> second open refused. Prints the canary string for the disk/log grep after.
Run: pass-cli run --env-file D:/scratchpad/nuc/session-2026-12-09/loops/crawl.refs -- <venv python> e2e_direct.py OUTDIR"""
import hashlib, os, secrets, sys
from playwright.sync_api import sync_playwright
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
canary = "ABYSS-DIRECT-CANARY-" + secrets.token_hex(8)
src = os.path.join(out, "canary.txt")
open(src, "w").write((canary + "\n") * 2000)
want = hashlib.sha256(open(src, "rb").read()).hexdigest()
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 823}, device_scale_factor=1)
    pg = ctx.new_page(); pg.on("console", lambda m: m.type == "error" and errs.append(m.text)); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.locator("input[type=password]").press("Enter"); pg.wait_for_timeout(4000)
    pg.goto("https://abyss.example.com/new"); pg.wait_for_timeout(2000)
    print("how cards:", pg.locator(".howb").all_inner_texts())
    pg.screenshot(path=os.path.join(out, "new-direct.png"), full_page=True)
    pg.set_input_files("#file", src); pg.wait_for_timeout(500)
    pg.click("#go")
    try:
        pg.wait_for_selector("#done:not(.hidden)", timeout=30000)
    except Exception:
        print("STUCK msg:", pg.inner_text("#msg"), "| errors:", errs); pg.screenshot(path=os.path.join(out, "stuck.png"), full_page=True); raise SystemExit(1)
    url = pg.input_value("#out"); print("link ok:", "/d/" in url and "#k=" in url)
    print("note:", pg.inner_text("#note"))
    pg.screenshot(path=os.path.join(out, "new-done.png"), full_page=True)
    pg.goto("https://abyss.example.com/sent"); pg.wait_for_timeout(2500)
    print("sent directs:", pg.inner_text("#directs")[:200].replace("\n", " | "))
    pg.screenshot(path=os.path.join(out, "sent.png"), full_page=True)
    # recipient: a fresh, signed-out browser
    rc = b.new_context(viewport={"width": 412, "height": 823}, accept_downloads=True); r = rc.new_page()
    r.on("pageerror", lambda e: errs.append("recipient: " + str(e)))
    r.goto(url); r.wait_for_selector("#get:not(.hidden)", timeout=15000)
    print("recipient title:", r.inner_text("#title"), "|", r.inner_text("#line"))
    r.screenshot(path=os.path.join(out, "recv-ready.png"), full_page=True)
    r.click("#get"); r.wait_for_selector("#done:not(.hidden)", timeout=60000)
    with r.expect_download() as dl:
        r.click("#save")
    got = dl.value.path(); ok = hashlib.sha256(open(got, "rb").read()).hexdigest() == want
    print("bytes equal:", ok, "| name:", dl.value.suggested_filename, "| address bar key gone:", "#k=" not in r.url)
    r.screenshot(path=os.path.join(out, "recv-done.png"), full_page=True)
    r2 = rc.new_page(); r2.goto(url); r2.wait_for_timeout(2500)
    print("second open:", r2.inner_text("#title"), "|", r2.inner_text("#line"))
    b.close()
print("console errors:", errs)
print("CANARY", canary)
