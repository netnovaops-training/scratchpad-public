"""Live check of the /casey and /jason backgrounds with temporary links (never printed, switched off after)."""
import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N = "BG check (temp)"
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for dev, page in (("z", "/casey"), ("jason", "/jason"), ("mom", "/")):
            link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' {dev}")
            assert "/d/" in link
            c = b.new_context(viewport={"width": 412, "height": 820}); pg = c.new_page()
            pg.goto(link, wait_until="load"); pg.goto("https://msdee.example.com" + page, wait_until="load"); pg.wait_for_timeout(2500)
            bg = pg.evaluate("getComputedStyle(document.body).backgroundImage.slice(0,40)")
            pg.screenshot(path=f"bg/live-{dev}.png"); print(page, pg.title(), bg); c.close()
        b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
