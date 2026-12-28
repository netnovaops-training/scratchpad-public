"""GUARD-12-21 live check as Mom: 4-page paper x2 copies -> 'This will print 8 pages' -> No -> no CUPS job;
x6 copies -> refused (24 > 20); then ONE real 1-page test sheet -> printer counter +1 exactly. Test items removed."""
import re, subprocess, time
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
N = "Guard test (temp)"
H = "{'X-Requested-With':'printdammit','Content-Type':'application/json'}"
def jobs(): return ssh("lpstat -h localhost -W all -o | wc -l")
def counter(): return int(ssh("curl -s -m 8 http://169.254.116.228/general/information.html | sed 's/<[^>]*>/|/g' | tr -s '|' | grep -o 'Page Counter|[0-9]*' | cut -d'|' -f2") or -1)
one = ssh("cd /mnt/pat-usb/papers/saver-test && printf '%s' '<html><body style=\"font:28px sans-serif;padding:80px\"><h1>Print Dammit test page</h1><p>1 page = 1 sheet. Jason checked the print guard on Dec 21.</p><p>You can recycle this page.</p></body></html>' > index.html && curl -s -o one.pdf -F files=@index.html http://127.0.0.1:3000/forms/chromium/convert/html && base64 -w0 one.pdf")
four = ssh("base64 -w0 /mnt/pat-usb/papers/saver-test/web4.pdf")
ids = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
        c = b.new_context(viewport={"width": 412, "height": 900}, is_mobile=True, has_touch=True)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link); pg.goto("https://msdee.example.com/", wait_until="load")
        up = lambda b64, name: pg.evaluate("""async ([b64, name]) => { const b = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
            const r = await fetch('/api/upload', {method:'PUT', headers:{'X-Requested-With':'printdammit','X-Filename':name}, body:b}); return (await r.json()).id; }""", [b64, name])
        t4 = up(four, "Guard test 4 pages.pdf"); ids.append(t4)
        j0 = jobs()
        pg.evaluate("state()"); card = pg.locator(f'#queue .item[data-id="{t4}"]'); card.locator(".printbtn").wait_for()
        card.locator(".copies").fill("2"); card.locator(".printbtn").click()
        pg.locator("#pconfirm").wait_for(state="visible"); q = pg.locator("#pcq").inner_text()
        focus_no = pg.evaluate("document.activeElement.classList.contains('pcno')")
        pg.screenshot(path="shots/guard-confirm.png")
        pg.locator(".pcno").click(); pg.wait_for_timeout(1500); no_job = jobs() == j0
        r24 = pg.evaluate(f"""async () => {{ const r = await fetch('/api/print', {{method:'POST', headers:{H}, body: JSON.stringify({{id:'{t4}', copies: 6}})}}); return [r.status, (await r.json()).error]; }}""")
        jpg = pg.evaluate(f"""async () => {{ const r = await fetch('/api/print', {{method:'POST', headers:{H}, body: JSON.stringify({{id:'{t4}', copies: 1, per_page: {{"1": 30}}}})}}); return r.status; }}""")
        still_no_job = jobs() == j0
        # the one real sheet
        t1 = up(one, "Guard test 1 page.pdf"); ids.append(t1)
        before = counter()
        pg.evaluate("state()"); c1 = pg.locator(f'#queue .item[data-id="{t1}"]'); c1.locator(".printbtn").wait_for()
        c1.locator(".printbtn").click(); pg.wait_for_timeout(1500)
        dup = pg.evaluate(f"""async () => (await (await fetch('/api/print', {{method:'POST', headers:{H}, body: JSON.stringify({{id:'{t1}', copies: 1}})}})).json()).already_sent""")
        after = before
        for _ in range(30):
            time.sleep(4); after = counter()
            if after - before >= 1 and not ssh("lpstat -h localhost -o"): break
        time.sleep(10); after = counter()
        print("confirm:", repr(q), "focus on No:", focus_no, "| No -> no job:", no_job, "| 6 copies x4:", r24,
              "| page x30:", jpg, "| still no job:", still_no_job, "| double tap already_sent:", dup,
              "| counter", before, "->", after, "delta", after - before, "| errors:", errs)
        for i in ids:
            pg.evaluate(f"fetch('/api/delete', {{method:'POST', headers:{H}, body: JSON.stringify({{id:'{i}'}})}})")
        pg.wait_for_timeout(1000); c.close(); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
    print("orders:", ssh("tail -4 /home/user/print-files/prints.jsonl"))
