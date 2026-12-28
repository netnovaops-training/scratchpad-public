"""12-22 live check: practice + timeline on the My jobs card, as Jason and as Mom. Reads only. Never opens an apply link. Temp links are switched off."""
import json, subprocess
from playwright.sync_api import sync_playwright
SITE = "https://msdee.example.com"; res = {}
pat = lambda c: subprocess.run(["ssh", "-p", "850", "jason@100.64.0.16", c], capture_output=True, text=True, check=True).stdout.strip()
OFF = """docker exec printdammit python3 -c "
import devices
rows=devices._load()
[r.update(off=1) for r in rows if r['name'].startswith('practice test')]
devices._save(rows)
print(sum(1 for r in rows if r['name'].startswith('practice test') and not r.get('off')))" """
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, other in (("jason", "Supervise and support a team"), ("mom", "single sign-on")):
            link = pat(f"docker exec printdammit python3 /app/devices.py new 'practice test {w} (temp)' {w}"); pg = b.new_context(viewport={"width": 390, "height": 900}, device_scale_factor=2).new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto(link, wait_until="load"); pg.locator("#jobs .jbiv").wait_for(timeout=20000); r = res[w] = {}
            raw = pg.evaluate("fetch('/api/jobs/interview').then(r=>r.text())"); r["other_person_inside"] = other in raw; r["questions"] = len(json.loads(raw)["questions"])
            pg.locator(".jbiv > summary").click(); n = pg.locator(".jbiv details.apmore2"); r["all"] = n.count()
            pg.locator('.jbiv [data-kind="soft"]').click(); r["soft"] = n.count(); pg.locator('.jbiv [data-kind="hard"]').click(); r["hard"] = n.count()
            pg.locator(".jbiv details.apmore2 > summary").first.click(); pg.locator(".jbiv").screenshot(path=f"out/iv/{w}-practice-card.png")
            pg.locator(".jbtl > summary").click(); pg.locator(".jbtl").screenshot(path=f"out/iv/{w}-timeline-card.png")
            r["pdfs"] = [pg.evaluate(f"fetch('/api/jobs/{k}.pdf').then(async r=>[r.status,(await r.blob()).size])") for k in ("practice", "timeline")]
            r["sideways"] = pg.evaluate("document.documentElement.scrollWidth > innerWidth"); r["errors"] = errs
        b.close()
finally:
    res["links_left_on"] = pat(OFF); print(json.dumps(res, indent=1))
