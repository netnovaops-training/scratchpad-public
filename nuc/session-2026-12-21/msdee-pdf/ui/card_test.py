"""Part 1 check: Mom's print cards at phone + PC size. Never presses Print. Temp link off after."""
import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N = "Card test (temp)"
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
        for w, h, tag in ((412, 900, "phone"), (320, 800, "320"), (1280, 900, "pc")):
            c = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=w < 500, has_touch=w < 500)
            pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
            pg.goto(link, wait_until="load"); pg.goto("https://msdee.example.com/", wait_until="load"); pg.wait_for_timeout(2500)
            card = pg.locator("#queue .item").first
            card.scroll_into_view_if_needed()
            c0 = card.locator(".copies").input_value(); card.locator(".more").click(); c1 = card.locator(".copies").input_value()
            card.locator(".less").click(); c2 = card.locator(".copies").input_value()
            closed = not card.locator("details.extras").evaluate("d => d.open")
            card.locator("details.extras summary").click(); pg.wait_for_timeout(300)
            card.screenshot(path=f"shots/card-{tag}.png")
            two = card.locator(".two").evaluate("e => [...e.children].map(x => Math.round(x.getBoundingClientRect().top))")
            over = pg.evaluate("document.documentElement.scrollWidth > innerWidth")
            print(tag, "| copies", c0, c1, c2, "| extras closed at start:", closed, "| look/share same row:", len(set(two)) == 1, "| sideways scroll:", over, "| errors:", errs)
            c.close()
        b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
