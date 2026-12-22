"""PAGES-12-21: per-page − n + on Mom's card. Print is intercepted in the browser (nothing reaches the printer):
page 1 x3, page 2 x0 -> body per_page {1:3,3:1,4:1}; summary words; copies 6 -> over 20 notice, Print held."""
import json, subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
N = "Pages test (temp)"; H = "{'X-Requested-With':'printdammit','Content-Type':'application/json'}"
four = ssh("base64 -w0 /mnt/pat-usb/papers/saver-test/web4.pdf"); tid = None
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
        c = b.new_context(viewport={"width": 412, "height": 900}, is_mobile=True, has_touch=True)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        sent = []
        def fake(route):
            sent.append(json.loads(route.request.post_data or "{}"))
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "sheets": 5}))
        pg.route("**/api/print", fake)
        pg.goto(link); pg.goto("https://msdee.example.com/", wait_until="load")
        tid = pg.evaluate("""async b64 => { const b = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
            const r = await fetch('/api/upload', {method:'PUT', headers:{'X-Requested-With':'printdammit','X-Filename':'Pages test.pdf'}, body:b}); return (await r.json()).id; }""", four)
        pg.evaluate("state()"); card = pg.locator(f'#queue .item[data-id="{tid}"]'); card.locator(".tp.pc").first.wait_for(timeout=60000)
        s0 = card.locator(".tnote").inner_text()
        t1 = card.locator('.tp[data-n="1"]'); t1.locator(".tplus").click(); card.locator('.tp[data-n="1"] .tplus').click()
        card.locator('.tp[data-n="2"] .tpimg').click()
        s1 = card.locator(".tnote").inner_text()
        card.scroll_into_view_if_needed(); pg.wait_for_timeout(2500); card.screenshot(path="shots/pages-phone.png")
        card.locator(".printbtn").click(); pg.wait_for_timeout(800)
        body = sent[-1] if sent else None
        card.locator(".copies").fill("6"); card.locator(".copies").dispatch_event("input")
        s2 = card.locator(".tnote").inner_text(); n_before = len(sent)
        card.locator(".printbtn").click(); pg.wait_for_timeout(800); held = len(sent) == n_before
        pg.set_viewport_size({"width": 320, "height": 800}); pg.wait_for_timeout(300)
        w320 = pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print("start:", s0, "|| after:", s1, "|| body:", body, "|| x6:", s2, "| print held:", held, "| 320 ok:", w320, "| errors:", errs)
        pg.unroute("**/api/print")
        pg.evaluate(f"fetch('/api/delete', {{method:'POST', headers:{H}, body: JSON.stringify({{id:'{tid}'}})}})"); pg.wait_for_timeout(800)
        c.close(); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
