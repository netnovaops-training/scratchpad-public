"""Live check: PDFs become notes. Made-up content; own test notes are deleted; temp link switched off; nobody else's note is touched."""
import io, json, subprocess, time
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
SITE = "https://msdee.example.com"; res = {}; ids = []
pat = lambda c: subprocess.run(["ssh", "-p", "850", "jason@100.64.0.16", c], capture_output=True, text=True).stdout.strip()
OFF = """docker exec printdammit python3 -c "
import devices
r=devices._load();[x.update(off=1) for x in r if x['name'].startswith('pdf test')];devices._save(r);print(sum(1 for x in r if x['name'].startswith('pdf test') and not x.get('off')))" """
def page(lines):
    im = Image.new("L", (1700, 2200), 255); d = ImageDraw.Draw(im); f = ImageFont.truetype("arial.ttf", 48)
    for i, s in enumerate(lines): d.text((150, 200 + i * 110), s, font=f, fill=0)
    return im
a, b = page(["Tool Fair Rules, page one", "Bring gloves and a photo ID.", "Call 555-0128 with questions.", "The fair is on January 9, 2027."]), page(["Page two of the rules", "Sign up at www.example.com/toolfair", "The fee is $15.00 for each table.", "Thank you for helping out."])
s = io.BytesIO(); a.save(s, "PDF", save_all=True, append_images=[b], resolution=200); scanned = s.getvalue()
with sync_playwright() as p:
    br = p.chromium.launch(); g = br.new_page(); g.set_content("<h1>Lease letter</h1><p>Rent of $900.00 is due February 1, 2027. Email office@example.com or visit https://example.org/pay.</p><p>This page has plenty of real words so nothing needs to be scanned at all.</p>"); real = g.pdf(); g.close()
    try:
        link = pat("docker exec printdammit python3 /app/devices.py new 'pdf test (temp)' jason"); c = br.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=2); g = c.new_page(); errs = []; g.on("pageerror", lambda e: errs.append(str(e)))
        g.goto(link, wait_until="load"); g.locator("#notes .ntadd").wait_for(timeout=20000); before = {x["id"] for x in g.evaluate("fetch('/api/notes').then(r=>r.json())")["notes"]}; res["notes_already_there"] = len(before)
        t = time.time(); g.set_input_files("#notes .ntfile", files=[{"name": "Lease letter.pdf", "mimeType": "application/pdf", "buffer": real}, {"name": "Scan_0042.pdf", "mimeType": "application/pdf", "buffer": scanned}, {"name": "broken.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 nope"}, {"name": "x.txt", "mimeType": "text/plain", "buffer": b"hello"}])
        while time.time() - t < 150:
            L = [x for x in g.evaluate("fetch('/api/notes').then(r=>r.json())")["notes"] if x["id"] not in before]; ids = [x["id"] for x in L]
            if len(L) >= 3 and all(x["state"] != "reading" for x in L): break
            time.sleep(2)
        res["secs"] = round(time.time() - t); res["said"] = g.inner_text("#notes .ntsay")
        for x in L: n = g.evaluate(f"fetch('/api/notes/{x['id']}').then(r=>r.json())"); res[n["title"]] = {"state": n["state"], "pages": n["pages"], "links": [y["text"] for y in n["links"]], "phones": [y["text"] for y in n["phones"]], "dates": n["dates"], "money": n["money"], "pics": len(n["pics"]), "original": n["original"], "words": len(n["text"].split())}
        for x in ids: pass
        good = next(x["id"] for x in L if "Tool" in x["title"] or "page one" in x["title"]); res["md"] = g.evaluate(f"fetch('/api/notes/{good}.md').then(r=>r.text())")[:160]; res["orig"] = g.evaluate(f"fetch('/api/notes/{good}/orig.pdf').then(async r=>[r.status,(await r.blob()).size])")
        g.locator("#notes").screenshot(path="pdf-412.png"); res["errors"] = errs
        for i in ids: g.evaluate("i=>fetch('/api/notes/delete',{method:'POST',headers:{'X-Requested-With':'printdammit','Content-Type':'application/json'},body:JSON.stringify({id:i})})", i)
        res["left_of_mine"] = len([x for x in g.evaluate("fetch('/api/notes').then(r=>r.json())")["notes"] if x["id"] in ids])
    finally:
        for i in ids:   # also after a failed check
            try: g.evaluate("i=>fetch('/api/notes/delete',{method:'POST',headers:{'X-Requested-With':'printdammit','Content-Type':'application/json'},body:JSON.stringify({id:i})})", i)
            except Exception: pass
        res["links_on"] = pat(OFF); print(json.dumps(res, indent=1)); br.close()
