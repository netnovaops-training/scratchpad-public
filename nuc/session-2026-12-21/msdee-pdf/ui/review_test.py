"""CAM-12-21 check: Jason's own camera photo (already in his list) -> Make it nicer opens the review sheet:
OCR words, AI fills fields live, preview renders; edit the title -> preview follows. Never saves or prints."""
import subprocess, sys, time
from playwright.sync_api import sync_playwright
def ssh(c): return subprocess.run(["ssh", "pat", c], capture_output=True, text=True, timeout=60).stdout.strip()
N, ITEM = "Review test (temp)", sys.argv[1]
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        link = ssh(f"docker exec printdammit python3 /app/devices.py new '{N}' jason"); assert "/d/" in link
        c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=1, is_mobile=True, has_touch=True)
        pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
        pg.goto(link, wait_until="load"); pg.goto("https://msdee.example.com/jason", wait_until="load")
        pg.wait_for_function("window.pdReview")
        t0 = time.time(); pg.evaluate(f"window.pdReview.fromItem('{ITEM}', 'nicer', 'auto')")
        pg.locator("#review").wait_for(state="visible")
        seen, words_at, first_field = [], None, None
        while time.time() - t0 < 300:
            st = pg.locator("#review .rvstat").inner_text()
            if not seen or seen[-1] != st: seen.append(st)
            if words_at is None and pg.locator("#review .rvwords pre").inner_text().strip(): words_at = round(time.time() - t0)
            if first_field is None and pg.locator("#review [name=title]").input_value(): first_field = round(time.time() - t0)
            if not pg.locator("#review .rvsave").is_disabled(): break
            if 20 < time.time() - t0 < 23: pg.screenshot(path="shots/review-filling.png")
            pg.wait_for_timeout(700)
        done_at = round(time.time() - t0)
        pg.wait_for_timeout(1500); pg.screenshot(path="shots/review-done-phone.png", full_page=False)
        words = pg.locator("#review .rvwords pre").inner_text()
        title = pg.locator("#review [name=title]").input_value()
        facts = pg.locator("#review .frow").count()
        pg.locator("#review [name=title]").fill("TEST TITLE 123"); pg.wait_for_timeout(2000)
        prev = pg.frame_locator("#review iframe").locator("h1").inner_text()
        pg.set_viewport_size({"width": 1280, "height": 900}); pg.wait_for_timeout(800); pg.screenshot(path="shots/review-done-pc.png")
        print("stages:", seen, "| words at", words_at, "s, chars:", len(words), "| first field at", first_field, "s | done at", done_at,
              "s | title:", title[:60], "| facts:", facts, "| preview follows edit:", prev == "TEST TITLE 123", "| errors:", errs)
        c.close(); b.close()
finally:
    print(ssh("docker exec printdammit python3 -c \"import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + N + "']; devices._save(rows); print('temp on:', sum(1 for r in rows if r['name']=='" + N + "' and not r.get('off')))\""))
