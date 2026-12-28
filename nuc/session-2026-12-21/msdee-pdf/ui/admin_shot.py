"""Live check: Admin group only on /jason; usual searches per person. Temp links, switched off after."""
import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N = "Admin check (temp)"
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for dev, page in (("mom", "/"), ("z", "/casey"), ("jason", "/jason")):
            link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' {dev}"); assert "/d/" in link
            c = b.new_context(viewport={"width": 412, "height": 900}); pg = c.new_page()
            pg.goto(link, wait_until="load"); pg.goto("https://msdee.example.com" + page, wait_until="load"); pg.wait_for_timeout(2500)
            vis = pg.locator("#g-setup").is_visible()
            us = pg.evaluate("fetch('/api/find/usual',{headers:{'X-Requested-With':'printdammit'}}).then(r=>r.json())")
            print(page, "admin visible:", vis, "| usual searches:", us); c.close()
        b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
