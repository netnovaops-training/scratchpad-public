import os, subprocess
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
N = "Rescan test (temp)"
try:
    link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                    f"--use-file-for-fake-video-capture={os.path.abspath('fakecam.mjpeg')}"])
        c = b.new_context(viewport={"width": 412, "height": 860}, is_mobile=True, has_touch=True, permissions=["camera"], device_scale_factor=2)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link); pg.goto("https://msdee.example.com/", wait_until="load")
        pg.locator("#camchip").click(); pg.locator("#scan2 .s2done").wait_for(state="visible", timeout=30000)
        print("live camera:", repr(pg.locator("#scan2 .s2msg").inner_text()), "| light button shown:", pg.locator("#scan2 .s2light").is_visible())
        for f in ["good.jpg", "bad-blur.jpg", "bad-dark.jpg", "bad-glare.jpg"]:
            pg.locator("#scan2 .s2file").set_input_files(f); pg.wait_for_timeout(2500)
            q = pg.evaluate("(() => { const c = document.querySelector('#scan2 .s2res'); return document.querySelector('#scan2').dataset.bad })()")
            first = pg.locator("#scan2 .s2a button").first.inner_text()
            print(f, "| msg:", repr(pg.locator("#scan2 .s2msg").inner_text()), "| first button:", first, "| sharp:", pg.evaluate("document.querySelector('#scan2').dataset.sharp"))
            if f == "bad-blur.jpg": pg.screenshot(path="shots/rescan-blur.png")
        print("errors:", errs); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
