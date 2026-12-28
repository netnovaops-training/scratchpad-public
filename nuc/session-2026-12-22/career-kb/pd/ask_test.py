"""12-22 paste-a-link test, live: Jason shares a real company job link -> pack on the card. Then an Indeed link -> asked to paste. Test job is removed after."""
import json, subprocess, sys
from playwright.sync_api import sync_playwright
pat = lambda c: subprocess.run(["ssh", "pat", c], capture_output=True, text=True, check=True).stdout.strip()
OFF = """docker exec printdammit python3 -c "
import devices
rows=devices._load()
[r.update(off=1) for r in rows if r['name'].startswith('ask test')]
devices._save(rows)" """
R = {}
try:
    L = pat("docker exec printdammit python3 /app/devices.py new 'ask test (temp)' jason")
    with sync_playwright() as p:
        b = p.chromium.launch(); g = b.new_context(viewport={"width": 412, "height": 900}).new_page(); er = []; g.on("pageerror", lambda e: er.append(str(e))); g.goto(L, wait_until="load"); g.wait_for_timeout(2500)
        g.click("#jobs details summary"); g.fill(".jbask [name=link]", "https://to.indeed.com/aajwjqgnp8jh"); g.click(".jbask button"); g.wait_for_timeout(4000); R["indeed"] = g.inner_text(".jbask [role=status]")
        g.fill(".jbask [name=link]", sys.argv[1]); g.click(".jbask button"); g.wait_for_timeout(6000); R["link"] = g.inner_text(".jbask [role=status]"); R["sideways"] = g.evaluate("document.documentElement.scrollWidth>innerWidth")
        for i in range(24):
            if g.inner_text(".jbask [role=status]").startswith("Ready"): break
            g.wait_for_timeout(10000)
        R["done"] = g.inner_text(".jbask [role=status]"); R["secs"] = 6 + i * 10; c = g.locator("#jobs .jb").first; R["top"] = c.inner_text()[:110]; j = c.get_attribute("data-id")
        for x in ("resume.pdf", "cover.pdf", "resume.docx", "cover.docx"): R[x] = g.evaluate(f"fetch('/api/jobs/{j}/{x}').then(async r=>[r.status,(await r.arrayBuffer()).byteLength])")
        R["id"] = j; R["errors"] = er; b.close()
finally: pat(OFF)
print(json.dumps(R, indent=1, ensure_ascii=False))
