"""Fake camera (a white paper on a dark table) -> guided photo auto-takes -> Use this photo -> item in the list (12-21).
Prints the ids it made so they can be deleted."""
import sys, io
sys.path.insert(0, "D:/scratchpad/tools")
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
O = "D:/scratchpad/nuc/session-2026-12-21/msdee-pdf/ui/shots/"
MJ = "D:/scratchpad/nuc/session-2026-12-21/msdee-pdf/ui/shots/fakecam.mjpeg"
im = Image.new("RGB", (1280, 720), (60, 45, 35)); dr = ImageDraw.Draw(im)
dr.rectangle((490, 141, 790, 521), fill=(245, 245, 240))
f = ImageFont.truetype("arial.ttf", 22)
for i, t in enumerate(["VA North Las Vegas", "Monthly Class", "Healthy Cooking", "3rd Tuesday 10am-noon", "Room 1B  555-0126"]):
    dr.text((505, 160 + i * 40), t, fill=(20, 20, 20), font=f)
buf = io.BytesIO(); im.save(buf, "JPEG", quality=90); open(MJ, "wb").write(buf.getvalue() * 30)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", f"--use-file-for-fake-video-capture={MJ}"])
    ctx = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1, is_mobile=True, has_touch=True, permissions=["camera"])
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    assert sign_in(pg)
    pg.goto("https://msdee.example.com/jason", wait_until="load"); pg.wait_for_timeout(2000)
    pg.locator("#camchip").click(); pg.wait_for_selector("#snap[open]", timeout=10000)
    pg.wait_for_timeout(700); pg.screenshot(path=O + "snap-live.png")
    print("coach:", pg.locator("#snap .coach").inner_text())
    pg.wait_for_selector("#snap .snapdone:not([hidden])", timeout=15000)
    print("auto-taken; img", pg.evaluate("[document.querySelector('#snap img').naturalWidth, document.querySelector('#snap img').naturalHeight]"))
    pg.screenshot(path=O + "snap-taken.png")
    with pg.expect_response(lambda r: "/api/upload" in r.url) as resp:
        pg.locator("#snap .use").click()
    j = resp.value.json(); print("uploaded:", j.get("id"), j.get("name"))
    pg.wait_for_timeout(1500); print("msg:", pg.locator("#snap .sdmsg").inner_text())
    pg.screenshot(path=O + "snap-sent.png")
    print("errors:", errs)
    b.close()
