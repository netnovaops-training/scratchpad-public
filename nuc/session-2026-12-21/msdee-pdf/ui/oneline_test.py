import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
N = "Oneline test (temp)"; who = {"mom": "/", "jason": "/jason", "z": "/casey"}
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for k, path in who.items():
            link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' {k}"); assert "/d/" in link, link
            for w in (320, 412):
                c = b.new_context(viewport={"width": w, "height": 900}, device_scale_factor=1); pg = c.new_page(); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
                pg.goto(link); pg.goto("https://msdee.example.com" + path, wait_until="load"); pg.wait_for_timeout(1500)
                r = pg.evaluate("""[...document.querySelectorAll('#scope legend, #scope .chip')].map(e => {const b = e.getBoundingClientRect(); return [e.textContent.trim(), Math.round(b.top), Math.round(b.right)]})""")
                tops = {round(x[1] / 10) for x in r if x[0] != 'Also search'}
                over = pg.evaluate("document.documentElement.scrollWidth > innerWidth")
                print(path, w, [x[0] for x in r], "| one line:", len(tops) == 1, "| widest right:", max(x[2] for x in r), "| sideways scroll:", over, "| errors:", errs)
                if w == 412 and k == "jason": pg.locator("#scope").scroll_into_view_if_needed(); pg.screenshot(path="shots/oneline-jason.png")
                c.close()
        b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
