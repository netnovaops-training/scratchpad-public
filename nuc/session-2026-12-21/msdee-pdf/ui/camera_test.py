"""CAM-12-21 live camera check with a fake camera (paper on a wood table). As Mom: Scan with camera -> outline +
wand -> auto-take -> flattened page -> Use this page -> Done, read it -> review sheet fills -> Save (NO print)
-> 2 new items (reviewed page + searchable scan) -> removed again."""
import os, subprocess, time
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
N = "Camera test (temp)"; H = "{'X-Requested-With':'printdammit','Content-Type':'application/json'}"
cam = os.path.abspath("fakecam.mjpeg")
try:
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                    f"--use-file-for-fake-video-capture={cam}"])
        link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
        c = b.new_context(viewport={"width": 412, "height": 860}, is_mobile=True, has_touch=True, permissions=["camera"])
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link); pg.goto("https://msdee.example.com/", wait_until="load")
        before = pg.evaluate("fetch('/api/state',{headers:{'X-Requested-With':'printdammit'}}).then(r=>r.json()).then(j=>(j.queue||j.items||j).map(x=>x.id))")
        t0 = time.time(); pg.locator("#camchip").click()
        pg.wait_for_timeout(1500); pg.screenshot(path="shots/cam-live.png")
        coach = pg.locator("#scan2 .s2coach").inner_text()
        pg.locator("#scan2 .s2done").wait_for(state="visible", timeout=30000); took = round(time.time() - t0, 1)
        pg.wait_for_timeout(500); pg.screenshot(path="shots/cam-flat.png")
        size = pg.evaluate("[document.querySelector('#scan2 .s2res').width, document.querySelector('#scan2 .s2res').height]")
        pg.locator("#scan2 .s2use").click(); pg.locator("#scan2 .s2b").wait_for(state="visible", timeout=30000)
        pg.locator("#scan2 .s2read").click()
        pg.locator("#review").wait_for(state="visible"); t1 = time.time()
        pg.wait_for_function("!document.querySelector('#review .rvsave').disabled", timeout=300000)
        read = round(time.time() - t1)
        pg.wait_for_timeout(1500); pg.screenshot(path="shots/cam-review.png")
        title = pg.locator("#review [name=title]").input_value()
        facts = [(r.locator(".fl").input_value(), r.locator(".fv").input_value()) for r in pg.locator("#review .frow").all()]
        words = pg.locator("#review .rvwords pre").text_content()
        pg.locator("#review .rvsave").click()
        pg.wait_for_function("!document.querySelector('#review').open", timeout=120000); pg.wait_for_timeout(1500)
        after = pg.evaluate("fetch('/api/state',{headers:{'X-Requested-With':'printdammit'}}).then(r=>r.json()).then(j=>(j.queue||j.items||j).map(x=>({id:x.id,name:x.name,status:x.status})))")
        new = [x for x in after if x["id"] not in before]
        print("coach:", coach, "| auto-took in", took, "s | flat size:", size, "| read in", read, "s | title:", title,
              "| facts:", facts[:6], "| OCR chars:", len(words or ""), "| new items:", new, "| errors:", errs)
        for x in new:
            pg.evaluate(f"fetch('/api/delete', {{method:'POST', headers:{H}, body: JSON.stringify({{id:'{x['id']}'}})}})")
        pg.wait_for_timeout(1000); c.close(); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
