"""12-22 My jobs card, live site. Never opens an apply link, never prints. Marks one job, checks it stuck, clears it.
Jason sees his; Mom has none yet so hers stays hidden; Casey gets 403; Mom can not fetch Jason's PDF; 320/412/1280 px."""
import json, subprocess
from playwright.sync_api import sync_playwright
SITE = "https://msdee.example.com"; SH = "D:/scratchpad/nuc/session-2026-12-22/career-kb/out"
pat = lambda c: subprocess.run(["ssh", "pat", c], capture_output=True, text=True, check=True).stdout.strip()
OFF = """docker exec printdammit python3 -c "
import devices
rows=devices._load()
[r.update(off=1) for r in rows if r['name'].startswith('jobs test')]
devices._save(rows)" """
R = {}
try:
    L = {w: pat(f"docker exec printdammit python3 /app/devices.py new 'jobs test {w} (temp)' {w}") for w in ("jason", "mom", "z")}
    with sync_playwright() as p:
        b = p.chromium.launch(); jid = None
        for w in ("jason", "mom", "z"):
            c = b.new_context(viewport={"width": 412, "height": 900}); g = c.new_page(); errs = []; g.on("pageerror", lambda e: errs.append(str(e)))
            g.goto(L[w], wait_until="load"); g.wait_for_timeout(2500); r = {"visible": g.is_visible("#jobs"), "errors": errs}
            r["api"] = g.evaluate("fetch('/api/jobs').then(r=>r.status)")
            if w == "jason":
                r["cards"] = g.locator("#jobs .jb").count(); f = g.locator("#jobs .jb").first; jid = f.get_attribute("data-id"); r["first"] = f.inner_text()[:170]
                r["pdf"] = g.evaluate(f"fetch('/api/jobs/{jid}/resume.pdf').then(async r=>[r.status,r.headers.get('content-type'),(await r.text()).slice(0,5)])")
                f.locator("[data-mark=applied]").click(); g.wait_for_timeout(900); r["said"] = g.inner_text("#jobs .jbsay")
                g.reload(wait_until="load"); g.wait_for_timeout(2000); x = g.locator(f'#jobs [data-id="{jid}"]'); r["kept"] = x.locator("[data-mark=applied]").get_attribute("aria-pressed")
                x.locator("[data-mark=applied]").click(); g.wait_for_timeout(900); r["cleared"] = g.locator(f'#jobs [data-id="{jid}"] [data-mark=applied]').get_attribute("aria-pressed")
                r["no_csrf"] = g.evaluate(f"fetch('/api/jobs/mark',{{method:'POST',body:JSON.stringify({{id:'{jid}',mark:'applied'}})}}).then(r=>r.status)")
                for wd in (320, 412, 1280):
                    g.set_viewport_size({"width": wd, "height": 900}); g.wait_for_timeout(300); r[f"sideways{wd}"] = g.evaluate("document.documentElement.scrollWidth>innerWidth")
                g.set_viewport_size({"width": 412, "height": 900}); f.screenshot(path=f"{SH}/jobs-412.png")
            elif jid: r["others_pdf"] = g.evaluate(f"fetch('/api/jobs/{jid}/resume.pdf').then(r=>r.status)")
            R[w] = r; c.close()
        b.close()
finally: pat(OFF)
print(json.dumps(R, indent=1, ensure_ascii=False))
