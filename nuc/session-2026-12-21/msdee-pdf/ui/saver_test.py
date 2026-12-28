"""Part 3 check: upload a 4-page web print as Mom, tap Save paper and ink -> 4 on 1 preview, Keep the original,
then make it again and check the print route refuses a stale copy. Never presses a Print button. Test item removed,
temp link off."""
import subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N = "Saver test (temp)"
H = "{'X-Requested-With':'printdammit','Content-Type':'application/json'}"
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
        c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1, is_mobile=True, has_touch=True)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link, wait_until="load"); pg.goto("https://msdee.example.com/", wait_until="load")
        data = list(open("saver-web4.pdf", "rb").read())
        tid = pg.evaluate("""async d => { const r = await fetch('/api/upload', {method:'PUT', headers:{'X-Requested-With':'printdammit',
          'X-Filename':'Saver test recipe.pdf'}, body: new Uint8Array(d)}); return (await r.json()).id; }""", data)
        pg.evaluate("state()")
        card = pg.locator(f'#queue .item[data-id="{tid}"]')
        card.locator(".saverbtn").wait_for(timeout=60000)
        card.locator(".saverbtn").click()
        card.locator(".saver").wait_for(timeout=60000)
        msg = card.locator(".saver .smsg").inner_text()
        pics = card.locator(".saver img").count()
        pg.wait_for_timeout(800)
        ok = pg.evaluate("[...document.querySelectorAll('.saver img')].every(i => i.complete && i.naturalWidth > 0)")
        card.scroll_into_view_if_needed(); card.screenshot(path="shots/saver-phone.png")
        wide = pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
        card.locator(".keeporig").click(); gone = card.locator(".saver").count() == 0 and card.locator(".saverbtn").count() == 1
        # stale check: made from all pages, then ask to print with a different range -> 409 (no print)
        card.locator(".saverbtn").click(); card.locator(".saver").wait_for(timeout=60000)
        stale = pg.evaluate(f"""async () => (await fetch('/api/print', {{method:'POST', headers:{H},
          body: JSON.stringify({{id:'{tid}', saver:true, range:'1-2', copies:1}})}})).status""")
        pg.set_viewport_size({"width": 320, "height": 800}); pg.wait_for_timeout(300)
        w320 = pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
        pg.evaluate(f"fetch('/api/delete', {{method:'POST', headers:{H}, body: JSON.stringify({{id:'{tid}'}})}})")
        pg.wait_for_timeout(1000)
        print("msg:", msg, "| after pics:", pics, "loaded:", ok, "| keep original closes:", gone,
              "| stale saver print status:", stale, "| no sideways 412/320:", wide, w320, "| errors:", errs)
        c.close(); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
