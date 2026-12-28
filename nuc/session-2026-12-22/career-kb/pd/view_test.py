"""Live: jobs in their own tab; clear Jason's list with the real button (he asked), prove it can come back, leave it cleared. Mom's list is only read."""
import json, subprocess
from playwright.sync_api import sync_playwright
pat = lambda c: subprocess.run(["ssh", "-p", "850", "jason@100.64.0.16", c], capture_output=True, text=True).stdout.strip(); r = {}
OFF = """docker exec printdammit python3 -c "
import devices
r=devices._load();[x.update(off=1) for x in r if x['name'].startswith('view test')];devices._save(r);print(sum(1 for x in r if x['name'].startswith('view test') and not x.get('off')))" """
with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        c = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=2); g = c.new_page(); er = []; g.on("pageerror", lambda e: er.append(str(e)))
        g.goto(pat("docker exec printdammit python3 /app/devices.py new 'view test jason' jason"), wait_until="load"); g.locator("#jobs .jbopen").wait_for(timeout=20000); g.wait_for_timeout(1500)
        r["home_shows_cards"] = g.locator("#jobs .jb").first.is_visible(); r["home_link"] = g.locator(".jbopen").get_attribute("href"); g.locator("#jobs").screenshot(path="out/view-home.png")
        with c.expect_page() as np: g.locator(".jbopen").click()
        t = np.value; t.on("pageerror", lambda e: er.append(str(e))); t.wait_for_load_state(); t.locator("#jobs .jb").first.wait_for(timeout=20000); r["tab"] = [t.url.split("/")[-1], t.title(), "notes visible", t.locator("#notes").is_visible(), "cards", t.locator("#jobs .jb").count()]
        t.locator("[data-all=clear]").click(); t.wait_for_timeout(1500); r["after_clear"] = [t.inner_text("#jobs .jbsay"), "cards", t.locator("#jobs .jb").count()]; t.screenshot(path="out/view-tab.png")
        t.locator("[data-all=show]").click(); t.locator("[data-all=restore]").click(); t.wait_for_timeout(1500); r["back"] = [t.inner_text("#jobs .jbsay"), t.locator("#jobs .jb").count()]
        t.locator("[data-all=clear]").click(); t.wait_for_timeout(1500); r["cleared_again"] = [t.inner_text("#jobs .jbsay"), t.locator("#jobs .jb").count()]; r["sideways"] = t.evaluate("document.documentElement.scrollWidth>innerWidth")
        m = b.new_context(viewport={"width": 412, "height": 900}).new_page(); m.goto(pat("docker exec printdammit python3 /app/devices.py new 'view test mom' mom"), wait_until="load"); r["mom_cleared"] = m.evaluate("fetch('/api/jobs').then(r=>r.json()).then(j=>[j.jobs.length, j.jobs.filter(x=>x.mark==='cleared').length])"); r["errors"] = er
    finally: r["links_on"] = pat(OFF); print(json.dumps(r, indent=1)); b.close()
