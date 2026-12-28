"""Live end-to-end: Job helper panel in Chromium against the real Print Dammit, with a made-up job page (never a real company). Test items go to the trash after."""
import json, shutil, subprocess, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright
ID = Path("ext-id.txt").read_text().strip(); res = {}
run = lambda h, c: subprocess.run(["ssh", *h, c], capture_output=True, text=True).stdout.strip(); PI = ["-p", "850", "jason@100.64.0.16"]; NUC = ["server@100.64.0.10"]
OFF = """docker exec printdammit python3 -c "
import devices
r=devices._load();[x.update(off=1) for x in r if x['name'].startswith('panel test')];devices._save(r);print(sum(1 for x in r if x['name'].startswith('panel test') and not x.get('off')))" """
post = "We need a help desk technician to answer tickets, reset Active Directory passwords, support Windows 11 and Microsoft 365, fix printers and network connections, and write clear guides. Requirements: CompTIA A+ and customer service experience. Pay is $24 an hour. " * 3
PAGE = f"""<!doctype html><meta charset=utf-8><title>job</title><h1>Zztest Help Desk Technician</h1><div class=company-name>Zztest Example Co</div><article>{post}</article>
<form onsubmit="window.sent=1;return false"><label>First name<input id=a></label><label>Email<input id=c></label><div><h3>Resume</h3><input type=file id=r style="display:none"></div><div><h3>Cover letter</h3><input type=file id=l style="display:none"></div><button>Submit</button></form>"""
tmp = Path(tempfile.mkdtemp()); shutil.copytree("ext", tmp / "ext"); m = json.loads((tmp / "ext/manifest.json").read_text()); m["host_permissions"].append("https://jobs.example.com/*"); (tmp / "ext/manifest.json").write_text(json.dumps(m))   # the test can't click the toolbar icon, so it grants the fake site
try:
    link = run(PI, "docker exec printdammit python3 /app/devices.py new 'panel test (temp)' jason")
    with sync_playwright() as p:
        c = p.chromium.launch_persistent_context(str(tmp / "prof"), channel="chromium", headless=True, args=[f"--disable-extensions-except={tmp/'ext'}", f"--load-extension={tmp/'ext'}"], accept_downloads=True, viewport={"width": 380, "height": 860})
        c.route("https://jobs.example.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body=PAGE))
        d = c.new_page(); d.goto(link, wait_until="load"); d.close(); j = c.new_page(); j.goto("https://jobs.example.com/apply")
        g = c.new_page(); errs = []; g.on("pageerror", lambda e: errs.append(str(e))); g.goto(f"chrome-extension://{ID}/panel.html")
        g.evaluate("async () => { const t = (await chrome.tabs.query({})).find(t => t.url?.startsWith('https://jobs.example.com')); chrome.tabs.query = async () => [t]; }")
        def until(f, s):
            end = time.time() + s
            while time.time() < end:
                if f(): return
                time.sleep(.3)
            raise SystemExit("waited too long: " + g.inner_text("#say"))
        t = time.time(); g.locator("#make").click()
        until(lambda: g.locator("#ready").is_visible() or not any(w in g.inner_text("#say") for w in ("Reading", "Sending", "Making", "Open a job")), 250)
        res["secs"] = round(time.time() - t, 1); res["say"] = g.inner_text("#say"); res["job"], res["fit"] = g.inner_text("#job"), g.inner_text("#fit")
        g.wait_for_timeout(22000); res["about"] = g.inner_text("#about")   # made-up company: must stay empty
        res["form_filled"] = g.evaluate("[form.elements.title.value, form.elements.company.value, form.elements.text.value.length>300, form.elements.link.value.startsWith('https://jobs.example.com')]")
        g.screenshot(path="panel.png", full_page=True)
        for k in ("resume", "cover", "fill", "fill"): g.locator("#" + k).click(); g.wait_for_timeout(900); res[k] = g.inner_text("#say")
        res["boxes"] = j.evaluate("[r.files[0]?.name, r.files[0]?.size, l.files[0]?.name, l.files[0]?.size, a.value, c.value, !!window.sent]")
        t = time.time(); g.locator("#make").click(); until(lambda: "already have" in g.inner_text("#say"), 30); res["second_time_secs"] = round(time.time() - t, 1); res["errors"] = errs
        o = c.new_page(); o.goto("https://msdee.example.com/jason", wait_until="load"); o.set_viewport_size({"width": 400, "height": 900}); o.locator(".jbopen").wait_for(timeout=20000); o.goto("https://msdee.example.com" + o.evaluate("new URL(document.querySelector('.jbopen').href).pathname + new URL(document.querySelector('.jbopen').href).search + new URL(document.querySelector('.jbopen').href).hash"), wait_until="load"); o.locator("#jobs .jbst > summary").click(); o.locator("#jobs .jbst").screenshot(path="style-card.png"); res["phone_buttons"] = o.locator("#jobs .jb").first.locator("[data-save]").inner_text()
        c.close()
finally:
    res["cleanup"] = run(NUC, "find ~/career-kb/jobs ~/career-kb/packs ~/career-packs/jason -maxdepth 1 -name 'zztest*' -exec trash-put {} +; cd ~/career-kb-tools && bash kb_publish.sh career-kb 'Remove panel test' | tail -1; python3 pd_jobs_sync.py | tail -c 90; find ~/career-kb ~/career-packs -name '*zztest*' -not -path '*/.git/*' | wc -l")
    res["pi_left"] = run(PI, "grep -c -i zztest ~/print-files/jobs/jason.json"); res["links_on"] = run(PI, OFF); print(json.dumps(res, indent=1, ensure_ascii=True))
