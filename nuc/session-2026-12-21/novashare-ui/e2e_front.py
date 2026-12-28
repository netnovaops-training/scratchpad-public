"""e2e_front.py (2026-12-21): Novashare /v2 signed in -> pick a file -> Save / Save + share / Share only ->
Share only -> Encrypted direct -> Abyss pop-up sends by itself -> the link. Screenshots to OUTDIR. Console errors."""
import os, sys
from playwright.sync_api import sync_playwright
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
src = os.path.join(out, "hello-note.txt"); open(src, "w").write("front door test\n" * 50)
errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 823}, device_scale_factor=2, color_scheme="dark")
    pg = ctx.new_page()
    ctx.on("console", lambda m: m.type == "error" and "cloudflareinsights" not in m.text and "ERR_NAME_NOT_RESOLVED" not in m.text and errs.append(m.text))
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.locator("input[type=password]").press("Enter"); pg.wait_for_timeout(4000)
    pg.goto("https://drop.example.com/v2"); pg.wait_for_timeout(2500)
    pg.screenshot(path=os.path.join(out, "front-1-drop.png"))
    pg.set_input_files("#pick", src); pg.wait_for_timeout(800)
    print("choice:", pg.locator("button.how .howt").all_inner_texts())
    pg.screenshot(path=os.path.join(out, "front-2-choice.png"))
    pg.locator("button.how", has_text="Share only").click(); pg.wait_for_timeout(500)
    print("hows:", pg.locator("button.how .howt").all_inner_texts())
    pg.screenshot(path=os.path.join(out, "front-3-how.png"))
    with pg.expect_popup() as pop:
        pg.locator("button.how", has_text="Encrypted direct").click()
    a = pop.value
    try:
        a.wait_for_selector("#done:not(.hidden)", timeout=20000)
    except Exception:
        a.screenshot(path=os.path.join(out, "front-stuck.png"))
        print("STUCK url:", a.url, "| opener:", a.evaluate("!!window.opener"), "| msg:", a.inner_text("#msg"), "| errs:", errs)
        print("drop COOP:", pg.evaluate("1"), ctx.request.get("https://drop.example.com/v2").headers.get("cross-origin-opener-policy"))
        raise SystemExit(1)
    url = a.input_value("#out")
    print("link:", "/d/" in url and "#k=" in url, "| note:", a.inner_text("#note"))
    a.screenshot(path=os.path.join(out, "front-4-link.png"))
    # tidy: wipe the test send from Sent
    a.goto("https://abyss.example.com/sent"); a.wait_for_timeout(2500)
    btns = a.locator("#directsList button"); n = btns.count()
    for i in range(n): btns.nth(0).click(); a.wait_for_timeout(800)
    print("wiped test sends:", n)
    b.close()
print("console errors:", errs)
