import os, subprocess, time
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
N = "Wait test (temp)"
try:
    link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' jason"); assert "/d/" in link
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                    f"--use-file-for-fake-video-capture={os.path.abspath('fakecam.mjpeg')}"])
        c = b.new_context(viewport={"width": 412, "height": 860}, is_mobile=True, has_touch=True, permissions=["camera"], device_scale_factor=2)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link); pg.goto("https://msdee.example.com/jason", wait_until="load")
        pg.locator("#camchip").click(); pg.locator("#scan2 .s2done").wait_for(state="visible", timeout=30000)
        pg.locator("#scan2 .s2use").click(); pg.locator("#scan2 .s2read").wait_for(state="visible", timeout=30000); pg.locator("#scan2 .s2read").click()
        pg.locator("#review").wait_for(state="visible"); pg.wait_for_timeout(800)
        st = lambda: pg.evaluate("[document.querySelector('#review .rvform').inert, !document.querySelector('#review .rvwait').hidden, document.querySelector('#review .rvagain').disabled]")
        print("while reading [locked, wait panel shown, again disabled]:", st()); pg.screenshot(path="shots/review-wait.png")
        pg.wait_for_function("!document.querySelector('#review .rvsave').disabled", timeout=300000)
        print("done 1 [locked, panel, again disabled]:", st(), "| title:", pg.locator("#review [name=title]").input_value())
        pg.locator("#review .rvagain").click(); pg.wait_for_timeout(1000)
        print("after Read it again [locked, panel, again disabled]:", st())
        pg.wait_for_function("!document.querySelector('#review .rvsave').disabled", timeout=300000)
        print("done 2 [locked, panel, again disabled]:", st(), "| title:", pg.locator("#review [name=title]").input_value())
        pg.on("dialog", lambda d: d.accept()); pg.locator("#review .rvquit").click()
        print("errors:", errs); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
