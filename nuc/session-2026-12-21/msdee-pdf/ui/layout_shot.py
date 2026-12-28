"""Full-page phone shot of Mom's home page + the share sheet layout, for the layout plan. Temp link, off after."""
import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N = "Layout shot (temp)"
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
        c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1, is_mobile=True, has_touch=True)
        pg = c.new_page(); pg.goto(link, wait_until="load"); pg.goto("https://msdee.example.com/", wait_until="load"); pg.wait_for_timeout(3000)
        pg.screenshot(path="shots/layout-mom-full.png", full_page=True)
        print(pg.evaluate("[...document.querySelectorAll('main > section, main > details, main > div')].map(e => (e.id || e.className) + ': ' + (e.querySelector('h2,summary')?.innerText || '').slice(0,50)).join('\\n')"))
        c.close(); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
