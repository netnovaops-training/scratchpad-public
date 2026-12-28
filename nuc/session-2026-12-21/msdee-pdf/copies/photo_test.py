"""12-22 photo card check on the live site: Whole picture / Fill the page + Copy picture. NEVER prints:
/api/print is answered by the test itself (page.route) and the request body is checked for fill.
Uploads one small PNG as Mom (temp link), then removes it everywhere with pd_test_clean.py and switches the link off.
"""
import io
import json
import subprocess

from PIL import Image
from playwright.sync_api import sync_playwright

SITE = "https://msdee.example.com"
SHOTS = "D:/scratchpad/nuc/session-2026-12-21/msdee-pdf/copies"


def pat(cmd):
    return subprocess.run(["ssh", "pat", cmd], capture_output=True, text=True, check=True).stdout.strip()


OFF = """docker exec printdammit python3 -c "
import devices
rows=devices._load()
[r.update(off=1) for r in rows if r['name'].startswith('photo test')]
devices._save(rows)" """

buf = io.BytesIO()
Image.new("RGB", (800, 500), (120, 80, 200)).save(buf, "PNG")
res, item = {}, None
try:
    link = pat("docker exec printdammit python3 /app/devices.py new 'photo test mom (temp)' mom")
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 412, "height": 900})
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=SITE)
        pg = ctx.new_page()
        errs, sent = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/api/print", lambda r: (sent.append(r.request.post_data_json),
                                            r.fulfill(status=200, json={"ok": True, "sheets": 1, "note": "test"})))
        pg.goto(link, wait_until="load")
        pg.wait_for_timeout(1500)
        pg.set_input_files("#file", files=[{"name": "photo-test.png", "mimeType": "image/png", "buffer": buf.getvalue()}])
        card = pg.locator(".item", has_text="photo-test").first
        card.wait_for(timeout=20000)
        item = card.get_attribute("data-id")
        pg.wait_for_timeout(1500)
        res["chips"] = card.locator(".fitfill .chip").all_inner_texts()
        res["fit_pressed"] = card.locator(".fitfill .fit").get_attribute("aria-pressed")
        card.locator(".fitfill .fill").click()
        res["fill_pressed"] = card.locator(".fitfill .fill").get_attribute("aria-pressed")
        card.screenshot(path=f"{SHOTS}/photo-card-412.png")
        card.locator(".printbtn").click()
        pg.wait_for_timeout(1500)
        res["print_body_fill"] = sent[-1].get("fill") if sent else None
        card = pg.locator(f'.item[data-id="{item}"]')
        card.locator(".copypic").click()
        pg.wait_for_timeout(2000)
        res["clip_types"] = pg.evaluate("navigator.clipboard.read().then(a => a.flatMap(i => i.types))")
        res["sideways"] = pg.evaluate("document.documentElement.scrollWidth > innerWidth")
        res["errors"] = errs
        b.close()
finally:
    if item:
        res["clean"] = pat(f"python3 ~/print-dammit/pd_test_clean.py {item}")[-300:]
    pat(OFF)
print(json.dumps(res, indent=1))
