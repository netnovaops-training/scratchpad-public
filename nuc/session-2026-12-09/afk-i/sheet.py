import sys
sys.path.insert(0, "D:/scratchpad/tools")
from playwright.sync_api import sync_playwright
from ticket_shot import sign_in
from PIL import Image
PAGES = ["/help/", "/apps/", "/notes.html", "/library/", "/documents/", "/projects/", "/learning/", "/tickets/done", "/tickets/reports/"]
with sync_playwright() as pw:
    b = pw.chromium.launch(); c0 = b.new_context(); p0 = c0.new_page(); sign_in(p0); st = c0.storage_state(); c0.close()
    for scheme in ("light", "dark"):
        c = b.new_context(storage_state=st, viewport={"width": 390, "height": 844}, color_scheme=scheme); ims = []
        for path in PAGES:
            p = c.new_page(); p.goto("https://example.com" + path, wait_until="load"); p.wait_for_timeout(1500)
            f = f"C:/tmp/h8/s-{scheme}-{path.strip('/').replace('/', '_') or 'root'}.png"; p.screenshot(path=f); ims.append(Image.open(f)); p.close()
        W = 390; o = Image.new("RGB", (W * len(ims) + 10 * len(ims), 844), "white")
        for i, im in enumerate(ims): o.paste(im, (i * (W + 10), 0))
        o.thumbnail((2600, 2600)); o.save(f"C:/tmp/h8/sheet-{scheme}.png"); c.close()
    b.close()
