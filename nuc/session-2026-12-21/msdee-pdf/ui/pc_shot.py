"""PC-size screenshots of the home page, Find (with a search) and /howto. Temp link, switched off after."""
import subprocess, sys
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N = "PC check (temp)"; TAG = sys.argv[1] if len(sys.argv) > 1 else "before"
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
        c = b.new_context(viewport={"width": 1440, "height": 900}); pg = c.new_page()
        pg.goto(link, wait_until="load"); pg.wait_for_timeout(2500)
        pg.screenshot(path=f"bg/pc-home-{TAG}.png")
        pg.goto("https://msdee.example.com/find?q=va", wait_until="load"); pg.wait_for_timeout(4000)
        pg.screenshot(path=f"bg/pc-find-{TAG}.png")
        print(pg.evaluate("({w: innerWidth, fs: getComputedStyle(document.body).fontSize, main: (document.querySelector('main')||document.body).getBoundingClientRect().width})"))
        c.close(); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
