"""shots.py - Novashare / Abyss guide screenshots from the guide-shots sandbox (fake people Jason and Alex).
Needs the ssh tunnel: 18393, 18394, 18397 -> NUC loopback. Writes raw PNGs into OUT."""
import pathlib
import re
import sys

from playwright.sync_api import sync_playwright

OUT = pathlib.Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
PJ, PA = 18393, 18394
AB = "http://share.example"

DOC_HTML = """<!doctype html><meta charset=utf-8><style>
body{font:22px/1.5 'Segoe UI',sans-serif;margin:60px;color:#222;background:#fff}
h1{font-size:40px;margin:0 0 20px}li{margin:6px 0}</style>
<h1>Grocery list</h1><ul><li>Milk</li><li>Bread</li><li>Eggs (a dozen)</li><li>Apples</li><li>Rice</li>
<li>Tomatoes</li><li>Coffee</li></ul>"""

PICKER = """window.showDirectoryPicker = async () => {
  const root = await navigator.storage.getDirectory();
  return root.getDirectoryHandle('picked', { create: true });
};"""
FORM = """() => { const f = document.createElement('form'); f.method = 'POST'; f.action = '/share';
  f.enctype = 'multipart/form-data'; f.id = 'simshare';
  for (const [n, v] of [['title', ''], ['text', ''], ['url', '']]) { const i = document.createElement('input');
    i.type = 'hidden'; i.name = n; i.value = v; f.append(i); }
  const fi = document.createElement('input'); fi.type = 'file'; fi.name = 'files'; fi.multiple = true; fi.id = 'simfiles';
  f.append(fi); document.body.append(f); }"""

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome", headless=True, args=[
        "--disable-gpu", "--host-resolver-rules=MAP share.example:80 127.0.0.1:18397",
        "--unsafely-treat-insecure-origin-as-secure=http://share.example"])
    # the sample document: a one-page PDF and a picture of it
    d = b.new_page(viewport={"width": 700, "height": 900}, device_scale_factor=1)
    d.set_content(DOC_HTML)
    d.pdf(path=str(OUT / "Grocery list.pdf"), format="Letter")
    d.screenshot(path=str(OUT / "grocery-list.png"))
    d.close()

    errs = []
    phone = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                 color_scheme="dark")

    def ctx(port):
        c = b.new_context(base_url=f"http://localhost:{port}", accept_downloads=True, bypass_csp=True, **phone)
        c.add_init_script(PICKER)
        p = c.new_page()
        p.on("pageerror", lambda e: errs.append(str(e)))
        return c, p

    cj, J = ctx(PJ)
    ca, A = ctx(PA)

    def ready(pg, path):
        pg.goto(path)
        pg.wait_for_selector('body[data-ready="1"]', timeout=60000)

    def shot(pg, name, full=False):
        pg.wait_for_timeout(600)
        pg.screenshot(path=str(OUT / f"{name}.png"), full_page=full)

    def ack_all(pg):
        ready(pg, "/devices")
        for _ in range(5):
            ack = pg.locator("[data-ack]")
            if not ack.count():
                break
            ack.first.click()
            pg.wait_for_timeout(1500)
            pg.wait_for_selector('body[data-ready="1"]', timeout=60000)

    # (1) Devices page: register this phone as "My phone"
    ready(J, "/devices")
    J.fill("#label", "My phone")
    shot(J, "01-register-before", full=True)
    J.click("#register")
    J.wait_for_selector('body[data-ready="1"] #this-fp', timeout=60000)
    shot(J, "01-register-after", full=True)
    ready(A, "/devices")
    A.fill("#label", "Alex's phone")
    A.click("#register")
    A.wait_for_selector('body[data-ready="1"] #this-fp', timeout=60000)
    ack_all(J)
    ack_all(A)

    # (2) safety number with Alex
    ready(J, "/devices")
    J.locator("li[data-person=alex]").scroll_into_view_if_needed()
    shot(J, "02-safety-full", full=True)
    J.locator("li[data-person=alex]").screenshot(path=str(OUT / "02-safety-li.png"))
    J.click("[data-verify=alex]")
    J.wait_for_timeout(1500)
    J.wait_for_selector('body[data-ready="1"]', timeout=60000)
    J.locator("li[data-person=alex]").screenshot(path=str(OUT / "02-safety-verified.png"))
    ready(A, "/devices")
    A.click("[data-verify=jason]")
    A.wait_for_timeout(1500)

    # (3) Notify me on this device
    ready(J, "/devices")
    J.wait_for_timeout(2500)
    shot(J, "03-devices-full", full=True)
    if J.locator("#push-box").count():
        J.locator("#push-box").scroll_into_view_if_needed()
        J.locator("#push-box").screenshot(path=str(OUT / "03-push-box.png"))
        shot(J, "03-push-view")

    # (4) Share -> Novashare picker
    J.goto("/sending")
    J.evaluate("navigator.serviceWorker.register('/sw.js')")
    J.wait_for_function("!!navigator.serviceWorker.controller", timeout=30000)
    J.goto("/sending")
    J.wait_for_function("!!navigator.serviceWorker.controller", timeout=30000)
    J.evaluate(FORM)
    J.set_input_files("#simfiles", [str(OUT / "Grocery list.pdf")])
    with J.expect_navigation(url=re.compile(r"/relay/share\?k="), timeout=60000):
        J.evaluate("document.getElementById('simshare').submit()")
    J.wait_for_selector('body[data-ready="1"]', timeout=60000)
    J.check("#p-alex")
    shot(J, "04-picker")
    shot(J, "04-picker-full", full=True)
    J.click("#send")
    J.wait_for_selector("body[data-done=e2e]", timeout=300000)
    shot(J, "05-picker-sent")

    # (5) sender's status
    ready(J, "/relay/send")
    J.wait_for_timeout(1500)
    shot(J, "05-sent-full", full=True)
    li = J.locator("li[data-sent-id]").first
    if li.count():
        li.screenshot(path=str(OUT / "05-sent-li.png"))

    # (6) receiver's inbox item
    ready(A, "/relay/inbox")
    card = A.locator("#inbox li", has=A.locator(".fname", has_text="Grocery list"))
    card.locator(".fname").wait_for(timeout=60000)
    A.wait_for_timeout(1000)
    shot(A, "06-inbox")
    shot(A, "06-inbox-full", full=True)
    card.screenshot(path=str(OUT / "06-inbox-card.png"))
    # (7) accept -> saved
    if A.locator("#use-folder, #pick-folder").count():
        pass
    card.locator("[data-act=accept]").click()
    A.wait_for_selector("#inbox li [data-saved='1'], #done li", timeout=180000)
    A.wait_for_timeout(1500)
    shot(A, "07-saved")
    shot(A, "07-saved-full", full=True)
    ready(J, "/relay/send")
    J.wait_for_timeout(1500)
    shot(J, "07-sender-saved-full", full=True)
    li = J.locator("li[data-sent-id]").first
    if li.count():
        li.screenshot(path=str(OUT / "07-sender-li.png"))

    # (8) Abyss /new: one-time link with a PIN
    cs = b.new_context(extra_http_headers={"X-Auth-Email": "pw@example.test"}, **phone)
    S = cs.new_page()
    S.on("pageerror", lambda e: errs.append("abyss-new " + str(e)))
    S.goto(AB + "/new")
    S.set_input_files("#file", [str(OUT / "grocery-list.png")])
    S.fill("#to", "Alex")
    S.fill("#pin", "482915")
    shot(S, "08-new-filled", full=True)
    S.click("#go")
    S.wait_for_selector("#done:not(.hidden)", timeout=60000)
    shot(S, "08-new-done", full=True)
    link = S.input_value("#out")
    # (9) viewer
    cv = b.new_context(**phone)
    V = cv.new_page()
    V.on("pageerror", lambda e: errs.append("abyss-view " + str(e)))
    V.goto(link)
    V.wait_for_selector("#pinBox:not(.hidden)", timeout=20000)
    shot(V, "09-pin")
    V.fill("#pin", "482915")
    V.click("#unlock")
    V.wait_for_selector("#stage:not(.hidden)", timeout=30000)
    V.wait_for_timeout(1800)
    shot(V, "09-hold")
    # (10) a capture attempt while viewing: hold, then the screenshot key
    V.mouse.move(195, 422)
    V.mouse.down()
    V.wait_for_timeout(1500)
    shot(V, "10-viewing")
    V.keyboard.press("PrintScreen")
    V.wait_for_timeout(1200)
    shot(V, "10-burned")
    V.mouse.up()
    b.close()

print("page errors:", errs[:5])
print("DONE")
