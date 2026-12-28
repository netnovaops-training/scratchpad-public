"""12-22 live: link -> files downloaded by themselves, timed. Also leads list, Copy buttons, practice, names of the files. Test job removed after."""
import json, subprocess, sys, time
from playwright.sync_api import sync_playwright
pat = lambda c: subprocess.run(["ssh", "pat", c], capture_output=True, text=True, check=True).stdout.strip()
OFF = """docker exec printdammit python3 -c "
import devices
rows=devices._load()
[r.update(off=1) for r in rows if r['name'].startswith('instant test')]
devices._save(rows)" """
R = {}
try:
    L = {w: pat(f"docker exec printdammit python3 /app/devices.py new 'instant test {w} (temp)' {w}") for w in ("jason", "mom")}
    with sync_playwright() as p:
        b = p.chromium.launch(); c = b.new_context(viewport={"width": 412, "height": 900}, accept_downloads=True); c.grant_permissions(["clipboard-read", "clipboard-write"], origin="https://msdee.example.com")
        g = c.new_page(); er = []; D = []; g.on("pageerror", lambda e: er.append(str(e))); g.on("download", lambda d: D.append(d.suggested_filename)); g.goto(L["jason"], wait_until="load"); g.wait_for_timeout(2500)
        g.click("#jobs .jbleads summary"); R["leads"] = g.locator(".jbleads .ap").count(); g.locator(".jbleads [data-lead]").first.click(); R["prefill"] = g.input_value(".jbask [name=title]") + " / " + g.input_value(".jbask [name=company]")
        j = g.locator("#jobs .jbl .jb").first; j.locator("summary", has_text="Answers").click(); j.locator("[data-copy]").first.click(); g.wait_for_timeout(400); R["copied"] = g.evaluate("navigator.clipboard.readText()")[:60]; R["practice"] = g.locator("#jobs summary", has_text="Practice").count()
        for k in ("title", "company", "text"): g.fill(f".jbask [name={k}]", "")
        g.fill(".jbask [name=link]", sys.argv[1]); t = time.time(); g.click(".jbask button.go")
        while time.time() - t < 200 and len(D) < 2: g.wait_for_timeout(500)
        R["seconds_to_files"] = round(time.time() - t); R["files"] = D; R["say"] = g.inner_text(".jbask [role=status]"); R["id"] = g.locator("#jobs .jbl .jb").first.get_attribute("data-id"); R["errors"] = er
        for w in (320, 412, 1280): g.set_viewport_size({"width": w, "height": 900}); g.wait_for_timeout(200); R[f"sideways{w}"] = g.evaluate("document.documentElement.scrollWidth>innerWidth")
        g.set_viewport_size({"width": 412, "height": 900}); g.locator("#jobs").screenshot(path="D:/scratchpad/nuc/session-2026-12-22/career-kb/out/jobs-new.png")
        m = b.new_context(viewport={"width": 412, "height": 900}).new_page(); m.goto(L["mom"], wait_until="load"); m.wait_for_timeout(2500); R["mom"] = [m.locator("#jobs .jbl .jb").count(), m.locator(".jbleads .ap").count()]; b.close()
finally: pat(OFF)
print(json.dumps(R, indent=1, ensure_ascii=False))
