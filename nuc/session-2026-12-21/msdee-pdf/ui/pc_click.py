"""PC click test after zoom: open a paper on Find, open Share, close it. Temp link, off after."""
import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N = "PC click (temp)"
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
        c = b.new_context(viewport={"width": 1440, "height": 900}); pg = c.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link, wait_until="load"); pg.goto("https://msdee.example.com/find?q=va", wait_until="load")
        pg.wait_for_selector(".hit", timeout=30000); pg.locator(".hit").first.click()
        pg.wait_for_selector("#viewer[open] .share", timeout=60000); pg.locator("#viewer .share").click()
        pg.wait_for_selector("#sharesheet[open]", timeout=10000); pg.screenshot(path="bg/pc-share-after.png")
        pg.locator("#sharesheet [data-s=close]").click(); pg.wait_for_timeout(800)
        print("viewer+share OK; sheet closed:", not pg.locator("#sharesheet[open]").count(), "errors:", errs); c.close(); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
