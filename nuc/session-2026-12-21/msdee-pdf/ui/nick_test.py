import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
N = "Name test (temp)"
try:
    link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' jason"); assert "/d/" in link
    with sync_playwright() as p:
        b = p.chromium.launch(); c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=2)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link); pg.goto("https://msdee.example.com/jason", wait_until="load"); pg.wait_for_timeout(1500)
        chips = pg.locator("#scope label").all_inner_texts()
        pg.locator("#scope").scroll_into_view_if_needed(); pg.screenshot(path="shots/names-jason.png")
        bad = pg.evaluate("document.body.innerText.includes('Zanetta')")
        print("chips:", chips, "| 'Zanetta' visible anywhere:", bad, "| errors:", errs); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
    print("cam test items left:", ssh("ls ~/print-files/queue 2>/dev/null | grep -c -e 8242ffee931be3a0 -e ce333f1dbd601d24"))
