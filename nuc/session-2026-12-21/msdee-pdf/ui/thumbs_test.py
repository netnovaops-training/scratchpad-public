"""Part 2 check: page pictures on Mom's 2-page card; tap page 2 -> range "1". Never presses Print. Temp link off."""
import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N = "Thumbs test (temp)"
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
        c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1, is_mobile=True, has_touch=True)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link, wait_until="load"); pg.goto("https://msdee.example.com/", wait_until="load")
        card = pg.locator("#queue .item").filter(has=pg.locator(".tp")).first
        card.locator(".tp").first.wait_for(timeout=60000)
        n = card.locator(".tp").count(); r0 = card.locator(".range").input_value(); note0 = card.locator(".tnote").inner_text()
        card.locator(".tp").nth(1).click(); r1 = card.locator(".range").input_value(); note1 = card.locator(".tnote").inner_text()
        card.scroll_into_view_if_needed(); pg.wait_for_timeout(800); card.screenshot(path="shots/thumbs-phone.png")
        card.locator(".tp").nth(1).click(); r2 = card.locator(".range").input_value()
        imgs = pg.evaluate("[...document.querySelectorAll('.tp img')].every(i => i.complete && i.naturalWidth > 0)")
        print("pages:", n, "| range all:", repr(r0), note0, "| after skip p2:", repr(r1), note1, "| back:", repr(r2), "| pictures loaded:", imgs, "| errors:", errs)
        c.close(); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
