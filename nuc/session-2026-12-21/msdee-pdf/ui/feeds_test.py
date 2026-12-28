import os, subprocess, time
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=90).stdout.strip()
N = "Feeds test (temp)"
try:
    link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' mom"); assert "/d/" in link
    with sync_playwright() as p:
        for f in ["fakecam", "white-on-white", "card"]:
            b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                        f"--use-file-for-fake-video-capture={os.path.abspath(f + '.mjpeg')}"])
            c = b.new_context(viewport={"width": 412, "height": 860}, is_mobile=True, has_touch=True, permissions=["camera"], device_scale_factor=2)
            pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
            pg.goto(link); pg.goto("https://msdee.example.com/", wait_until="load"); t0 = time.time()
            pg.locator("#camchip").click(); coach = []
            try:
                for _ in range(60):
                    if pg.locator("#scan2 .s2done").is_visible(): break
                    coach.append(pg.locator("#scan2 .s2coach").inner_text()); pg.wait_for_timeout(500)
                took = pg.locator("#scan2 .s2done").is_visible()
            except Exception as e: took = False
            size = pg.evaluate("(() => { const c = document.querySelector('#scan2 .s2res'); return c ? [c.width, c.height] : null })()")
            print(f, "| auto-took:", took, round(time.time() - t0, 1), "s | coach said:", sorted(set(coach)), "| page:", size,
                  "| msg:", repr(pg.locator("#scan2 .s2msg").inner_text()), "| errors:", errs)
            pg.screenshot(path=f"shots/feed-{f}.png"); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
