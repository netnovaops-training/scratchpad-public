"""Live test of typing focus mode + toner bar + askscango, on phone size, per person. Temp links, off after."""
import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N = "Focus test (temp)"
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for dev, page in (("mom", "/"), ("z", "/casey"), ("jason", "/jason")):
            link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' {dev}"); assert "/d/" in link
            c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1, is_mobile=True, has_touch=True)
            pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
            pg.goto(link, wait_until="load"); pg.goto("https://msdee.example.com" + page, wait_until="load"); pg.wait_for_timeout(3000)
            tb = pg.locator("#tonerlbl").inner_text() if pg.locator("#tonerbar").is_visible() else "hidden"
            if dev == "mom": pg.screenshot(path="bg/focus-0-idle.png")
            pg.locator("#findq").fill(""); pg.locator("#findq").press_sequentially("va", delay=80); pg.wait_for_timeout(1500)
            op = pg.evaluate("[getComputedStyle(document.querySelector('header')).opacity, getComputedStyle(document.querySelector('#askwrap')).opacity, getComputedStyle(document.querySelector('#findq').closest('.sbox')).opacity, Math.round(document.querySelector('#findq').getBoundingClientRect().top)]")
            if dev == "mom": pg.screenshot(path="bg/focus-1-find.png")
            pg.locator("#findx").click(); pg.wait_for_timeout(900)
            back = pg.evaluate("document.body.classList.contains('typing')")
            pg.locator("#askq").press_sequentially("when is my", delay=60); pg.wait_for_timeout(1200)
            op2 = pg.evaluate("[getComputedStyle(document.querySelector('#askwrap')).opacity, getComputedStyle(document.querySelector('#findq').closest('.sbox')).opacity]")
            if dev == "z": pg.screenshot(path="bg/focus-2-ask-casey.png")
            pg.locator("#askq").fill(""); pg.locator("#askq").dispatch_event("input"); pg.wait_for_timeout(600)
            n_scan = pg.evaluate("[document.querySelectorAll('#askgo').length, document.querySelectorAll('#askscango').length]")
            print(page, "| toner:", tb, "| find typing [header, ask, findbox, findq top]:", op, "| cleared->typing:", back,
                  "| ask typing [ask, findbox]:", op2, "| typing after clear:", pg.evaluate("document.body.classList.contains('typing')"), "| ids askgo/askscango:", n_scan, "| errors:", errs)
            c.close()
        b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
