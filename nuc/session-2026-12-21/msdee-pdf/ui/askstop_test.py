import subprocess, time
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
N = "Ask test (temp)"
try:
    link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' jason"); assert "/d/" in link
    with sync_playwright() as p:
        b = p.chromium.launch(); c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=2)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link); pg.goto("https://msdee.example.com/jason", wait_until="load"); pg.wait_for_timeout(1500)
        print("examples:", pg.locator(".askideas .chip").all_inner_texts())
        pg.fill("#askq", "test stop button"); pg.click("#askgo"); pg.click("#askout .askstop")
        print("after stop:", pg.locator("#askout .bub.ai").last.inner_text())
        pg.click("#askout .askdone"); print("after done, bubbles:", pg.locator("#askout .bub").count(), "| errors:", errs); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
