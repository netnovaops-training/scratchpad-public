"""e2e_household.py (2026-12-21): signed-in checks for the Abyss new icon + household direct share.
1. Abyss /new shows the new icon (the .hole picture loads, favicon link present).
2. Novashare /v2 as a HOUSEHOLD account: Jason's page with data-abyss blanked by a route (only data-direct left),
   pick -> Share only -> pop-up /d/send sends by itself -> link; a fresh signed-out browser downloads it, bytes equal.
3. Jason's own path still offers the 3 ways.
4. /d/send by hand with 2 files (zipped) -> link.
Run: pass-cli run --env-file .../crawl.refs -- <venv python> e2e_household.py OUTDIR"""
import os, re, sys
from playwright.sync_api import sync_playwright
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
src = os.path.join(out, "household-note.txt"); open(src, "w").write("household direct test\n" * 200)
src2 = os.path.join(out, "second.txt"); open(src2, "w").write("second file\n" * 50)
errs = []
def keep(m):
    if m.type == "error" and "cloudflareinsights" not in m.text and "ERR_NAME_NOT_RESOLVED" not in m.text:
        errs.append(m.text[:60] + " @ " + str(m.location.get("url", ""))[:70])
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 823}, device_scale_factor=2, color_scheme="dark", accept_downloads=True, service_workers="block")
    ctx.on("console", keep)
    pg = ctx.new_page()
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.locator("input[type=password]").press("Enter"); pg.wait_for_timeout(4000)

    # 1. icon
    pg.goto("https://abyss.example.com/new"); pg.wait_for_timeout(2000)
    bg = pg.evaluate("getComputedStyle(document.querySelector('.hole')).backgroundImage")
    ok = pg.evaluate("fetch('/album/icon-192.png').then(r => r.ok && r.headers.get('content-type'))")
    print("icon css:", "icon-192.png" in bg, "| icon fetch:", ok,
          "| favicon links:", pg.locator("link[rel=icon]").count())
    pg.screenshot(path=os.path.join(out, "hh-1-abyss-icon.png"), clip={"x": 0, "y": 0, "width": 412, "height": 300})

    # 3. Jason path still 3 ways
    pg.goto("https://drop.example.com/v2"); pg.wait_for_timeout(2500)
    pg.set_input_files("#pick", src); pg.wait_for_timeout(800)
    pg.locator("button.how", has_text="Share only").click(); pg.wait_for_timeout(500)
    print("jason hows:", pg.locator("button.how .howt").all_inner_texts())

    # 2. household simulation: blank data-abyss in the HTML
    def strip(route):
        r = route.fetch(); body = r.text()
        body = re.sub(r'data-abyss="https:[^"]*"', 'data-abyss=""', body)
        route.fulfill(response=r, body=body)
    pg.route("https://drop.example.com/v2", strip)
    pg.goto("https://drop.example.com/v2"); pg.wait_for_timeout(2500)
    print("household data-direct set:", bool(pg.evaluate("document.getElementById('flow').dataset.direct")),
          "| data-abyss:", repr(pg.evaluate("document.getElementById('flow').dataset.abyss")))
    pg.set_input_files("#pick", src); pg.wait_for_timeout(800)
    print("household choice:", pg.locator("button.how .howt").all_inner_texts())
    pg.screenshot(path=os.path.join(out, "hh-2-choice.png"))
    with pg.expect_popup() as pop:
        pg.locator("button.how", has_text="Share only").click()
    a = pop.value
    try:
        a.wait_for_selector("#done:not(.hidden)", timeout=25000)
    except Exception:
        a.screenshot(path=os.path.join(out, "hh-stuck.png"))
        print("STUCK", a.url.split("?")[0], "| msg:", a.inner_text("#msg"), "| errs:", errs); raise SystemExit(1)
    url = a.input_value("#out")
    print("household link:", "/d/" in url and "#k=" in url, "| note:", a.inner_text("#note"))
    a.screenshot(path=os.path.join(out, "hh-3-link.png"))
    pg.unroute("https://drop.example.com/v2")

    # recipient: fresh signed-out browser
    rc = b.new_context(viewport={"width": 412, "height": 823}, accept_downloads=True)
    rc.on("console", keep)
    r = rc.new_page(); r.goto(url); r.wait_for_timeout(1500)
    r.click("#get"); r.wait_for_selector("#done:not(.hidden)", timeout=20000)
    with r.expect_download() as dl:
        r.click("#save")
    got = open(dl.value.path(), "rb").read()
    print("recipient bytes equal:", got == open(src, "rb").read(), "| key gone from address:", "#k=" not in r.url)
    r2 = rc.new_page(); r2.goto(url); r2.wait_for_timeout(2500); print("second open:", r2.inner_text("#title"))
    rc.close()

    # 4. /d/send by hand, 2 files
    s = ctx.new_page(); s.goto("https://abyss.example.com/d/send"); s.wait_for_timeout(1500)
    s.screenshot(path=os.path.join(out, "hh-4-dsend.png"))
    s.set_input_files("#file", [src, src2]); s.wait_for_timeout(300)
    print("picked:", s.inner_text("#picked"))
    s.click("#go"); s.wait_for_selector("#done:not(.hidden)", timeout=25000)
    print("2-file link:", "#k=" in s.input_value("#out"))

    # tidy: wipe the unopened test send
    s.goto("https://abyss.example.com/sent"); s.wait_for_timeout(2500)
    btns = s.locator("#directsList button"); n = btns.count()
    for i in range(n): btns.nth(0).click(); s.wait_for_timeout(800)
    print("wiped test sends:", n)
    b.close()
print("console errors:", errs)
