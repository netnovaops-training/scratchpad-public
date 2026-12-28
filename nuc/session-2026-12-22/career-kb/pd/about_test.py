"""Live: the company section on the job cards, phone width, both people. Read only; the temp links are switched off at the end."""
import json, subprocess
from playwright.sync_api import sync_playwright
pat = lambda c: subprocess.run(["ssh", "-p", "850", "jason@100.64.0.16", c], capture_output=True, text=True).stdout.strip(); r = {}
OFF = """docker exec printdammit python3 -c "
import devices
r=devices._load();[x.update(off=1) for x in r if x['name'].startswith('about test')];devices._save(r);print(sum(1 for x in r if x['name'].startswith('about test') and not x.get('off')))" """
with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        for w in ("jason", "mom"):
            c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=2); g = c.new_page(); er = []; g.on("pageerror", lambda e: er.append(str(e)))
            g.goto(pat(f"docker exec printdammit python3 /app/devices.py new 'about test {w}' {w}"), wait_until="load"); g.locator("#jobs").wait_for(timeout=20000); g.wait_for_timeout(2500)
            h = g.locator(".jbopen").get_attribute("href"); g.evaluate("h=>location.href=h", h); g.wait_for_timeout(4000)   # his list is cleared, so look in its own tab
            api = g.evaluate("fetch('/api/jobs').then(r=>r.json()).then(d=>d.jobs.map(j=>[j.company,!!j.about,j.about?.watch.length||0]))"); show = g.locator("[data-all=show]")
            if show.count() and show.first.is_visible(): show.first.click(); g.wait_for_timeout(1000)
            D = g.locator("#jobs details", has_text="Is this company a good fit?"); r[w] = {"with_check": sum(1 for x in api if x[1]), "jobs": len(api), "sections": D.count(), "errors": er}
            for i in range(D.count()):
                if D.nth(i).is_visible() and (D.nth(i).locator("li").count() or i == D.count() - 1):
                    D.nth(i).locator("summary").click(); g.wait_for_timeout(300); D.nth(i).scroll_into_view_if_needed(); D.nth(i).screenshot(path=f"out/about-{w}.png"); r[w]["opened"] = D.nth(i).inner_text()[:500]; break
            r[w]["links_ok"] = D.locator("a").evaluate_all("a=>a.every(x=>x.href.startsWith('https:')&&x.rel.includes('noopener'))"); r[w]["sideways"] = g.evaluate("document.documentElement.scrollWidth>innerWidth")
    finally: r["links_on"] = pat(OFF); print(json.dumps(r, indent=1)); b.close()
