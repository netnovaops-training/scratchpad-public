import subprocess, time
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
N = "Back test (temp)"
try:
    link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' jason"); assert "/d/" in link
    with sync_playwright() as p:
        b = p.chromium.launch(); c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=2)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link); pg.goto("https://msdee.example.com/jason", wait_until="load"); pg.wait_for_timeout(1500)
        state = lambda: pg.evaluate("[document.body.classList.contains('typing'), getComputedStyle(document.querySelector('main>:not(.keep)')).opacity, document.querySelectorAll('#askout .bub').length, getComputedStyle(document.querySelector('#askwrap .askback')).display]")
        print("start [faded, other opacity, bubbles, back shown]:", state())
        pg.fill("#askq", "How do I apply for food stamps?"); pg.wait_for_timeout(600); print("typing:", state())
        pg.click("#askgo"); pg.wait_for_selector("#askout .askmore", timeout=150000); pg.wait_for_timeout(400)
        print("answered:", state()); pg.screenshot(path="shots/ask-back-before.png")
        pg.click("#askwrap .askback"); pg.wait_for_timeout(800); print("after Back:", state()); pg.screenshot(path="shots/ask-back-after.png")
        pg.fill("#askq", "Where is the VA office for DAV?"); pg.click("#askgo"); pg.wait_for_selector("#askout .askdone", timeout=150000)
        pg.click("#askout .askdone"); pg.wait_for_timeout(800); print("after Done:", state(), "| errors:", errs); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
