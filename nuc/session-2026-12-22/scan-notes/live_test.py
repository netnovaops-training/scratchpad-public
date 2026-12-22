"""12-22 live check of Scan to notes at phone size on the real site. A made-up flyer (no real data) is scanned as Jason through
the real buttons ("Use a photo I took"), then Mom's temp link must NOT see it. Never prints. Deletes the note, turns links off."""
import io, json, subprocess, sys, time
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
import qrcode
SITE = "https://msdee.example.com"; res = {}; nid = None; links = {}
pat = lambda c: subprocess.run(["ssh", "-p", "850", "jason@100.64.0.16", c], capture_output=True, text=True, check=True).stdout.strip()
OFF = """docker exec printdammit python3 -c "
import devices
rows=devices._load()
[r.update(off=1) for r in rows if r['name'].startswith('notes test')]
devices._save(rows)" """
im = Image.new("RGB", (1700, 2200), "white"); dr = ImageDraw.Draw(im); big, mid = ImageFont.truetype("arial.ttf", 84), ImageFont.truetype("arial.ttf", 46)
dr.text((120, 120), "Neighborhood Tool Fair", font=big, fill="black")
for i, s in enumerate(["Saturday, January 9, 2027 at 10:00 am", "1200 S Example Blvd, Las Vegas, NV 89102", "Call 555-0128 to save your place.", "Sign up by January 5, 2027 at www.example.com/toolfair", "Email fair@example.com with questions.", "Each table costs $15.00. Bring a photo ID and your own tools."]):
    dr.text((120, 320 + i * 100), s, font=mid, fill="black")
im.paste(qrcode.make("https://example.org/map?spot=9", box_size=14).convert("RGB"), (120, 1100))
buf = io.BytesIO(); im.save(buf, "JPEG", quality=92)
try:
    for w in ("jason", "mom"): links[w] = pat(f"docker exec printdammit python3 /app/devices.py new 'notes test {w} (temp)' {w}")
    with sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=2, accept_downloads=True)
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=SITE); pg = ctx.new_page(); errs = []; prints = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/api/print", lambda r: (prints.append(1), r.abort()))
        pg.goto(links["jason"], wait_until="load"); pg.locator("#notes").wait_for(timeout=20000)
        q0 = pg.evaluate("fetch('/api/state').then(r=>r.json()).then(j=>j.queue.length)")
        with pg.expect_file_chooser() as fc: pg.locator(".ntscan").click()
        fc.value.set_files(files=[{"name": "f.jpg", "mimeType": "image/jpeg", "buffer": buf.getvalue()}])
        pg.locator("#scan2 .s2use").wait_for(timeout=20000); pg.wait_for_timeout(800); pg.locator("#scan2 .s2use").click()
        pg.locator("#scan2 .s2note").wait_for(timeout=30000); res["old_button_hidden"] = not pg.locator("#scan2 .s2read").is_visible()
        t = time.time(); pg.locator("#scan2 .s2note").click()
        pg.locator("#notes .nttap a").first.wait_for(timeout=180000); res["secs_to_note"] = round(time.time() - t)
        nid = pg.locator("#notes .nt").first.get_attribute("data-id")
        res["title"] = pg.locator("#notes .nthead b").first.inner_text(); res["taps"] = pg.evaluate("[...document.querySelectorAll('#notes .nttap a')].map(a=>a.getAttribute('href'))")
        res["dates"] = pg.evaluate("fetch('/api/notes/%s').then(r=>r.json()).then(j=>[j.dates,j.money])" % nid)
        pg.locator("#notes [data-do=copy]").click(); pg.wait_for_timeout(1500); res["copied_md"] = pg.evaluate("navigator.clipboard.readText()")[:60]
        for ext in (".md", ".pdf"):
            with pg.expect_download() as dl: pg.locator(f'#notes a[href$="{ext}"]').click()
            res["file" + ext] = [dl.value.suggested_filename, len(open(dl.value.path(), "rb").read())]
        pg.locator("#notes").screenshot(path="note-412.png")
        try: pg.get_by_text("Short version", exact=True).wait_for(timeout=1000 * int(sys.argv[1] if len(sys.argv) > 1 else 1)); res["short"] = pg.evaluate("fetch('/api/notes/%s').then(r=>r.json()).then(j=>j.short)" % nid); pg.locator("#notes").screenshot(path="note-short-412.png")
        except Exception: res["short"] = "not yet"
        pg.locator("#notes [data-do=fix]").click(); pg.locator(".ntfix input").fill("Tool fair test"); pg.locator(".ntfix button").first.click(); pg.wait_for_timeout(1500); res["renamed"] = pg.locator("#notes .nthead b").first.inner_text()
        res["sideways"] = pg.evaluate("document.documentElement.scrollWidth > innerWidth"); res["print_list_grew"] = pg.evaluate("fetch('/api/state').then(r=>r.json()).then(j=>j.queue.length)") != q0
        c2 = b.new_context(viewport={"width": 412, "height": 900}); m = c2.new_page(); m.goto(links["mom"], wait_until="load"); m.locator("#notes").wait_for(timeout=20000)
        res["mom_list_has_it"] = nid in m.evaluate("fetch('/api/notes').then(r=>r.text())"); res["mom_codes"] = [m.evaluate(f"fetch('/api/notes/{nid}{s}').then(r=>r.status)") for s in ("", ".md", ".pdf", "/p01.jpg")]
        m.locator("#notes").screenshot(path="mom-empty-412.png")
        pg.on("dialog", lambda x: x.accept()); pg.locator("#notes [data-do=delete]").click(); pg.wait_for_timeout(1500); res["deleted"] = pg.evaluate(f"fetch('/api/notes/{nid}').then(r=>r.status)") == 404
        res["errors"], res["prints"] = errs, len(prints); b.close()
finally:
    if nid: pat(f"rm -rf -- /home/user/print-files/notes/jason/{nid}")
    pat(OFF)
    res["left"] = pat("ls ~/print-files/notes/* | wc -l; docker exec printdammit python3 -c \"import devices;print(sum(1 for r in devices._load() if r['name'].startswith('notes test') and not r.get('off')))\"")
    print(json.dumps(res, indent=1))
