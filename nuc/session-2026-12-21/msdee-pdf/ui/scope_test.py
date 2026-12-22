"""Live test of the "Also search" boxes (SCOPE-12-21) per person, phone size + one PC shot. Temp links, off after."""
import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N = "Scope test (temp)"
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for dev, page, q in (("mom", "/", "va"), ("z", "/casey", "va"), ("jason", "/jason", "va")):
            link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' {dev}"); assert "/d/" in link
            c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1, is_mobile=True, has_touch=True)
            pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
            pg.goto(link, wait_until="load"); pg.goto("https://msdee.example.com" + page, wait_until="load"); pg.wait_for_timeout(2500)
            boxes = pg.locator("#scope label").all_inner_texts()
            pg.screenshot(path=f"shots/scope-0-{dev}.png")
            pg.locator("#findq").press_sequentially(q, delay=80); pg.wait_for_timeout(2500)
            n0 = pg.locator("#results .hit").count(); vis = pg.evaluate("getComputedStyle(document.querySelector('#scope')).opacity")
            pg.locator("#scope input").first.check(); pg.wait_for_timeout(2500)
            n1 = pg.locator("#results .hit").count()
            pg.screenshot(path=f"shots/scope-1-{dev}.png")
            pg.reload(wait_until="load"); pg.wait_for_timeout(2000)
            kept = pg.evaluate("[...document.querySelectorAll('#scope input')].map(i => i.checked)")
            print(page, "| boxes:", boxes, "| own hits:", n0, "| after 1st box:", n1, "| scope opacity while typing:", vis, "| saved after reload:", kept, "| errors:", errs)
            c.close()
        b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
