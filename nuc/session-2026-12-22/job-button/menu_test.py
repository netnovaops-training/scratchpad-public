"""Live test of the upload menu: a made-up job on a stand-in for a job site (every request is answered here, no site is contacted), real papers from Print Dammit, cleaned up after.
The test copy opens the menu's closed shadow root so it can be read; nothing else differs."""
import json, shutil, subprocess, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright
run = lambda h, c: subprocess.run(["ssh", *h, c], capture_output=True, text=True).stdout.strip(); PI = ["-p", "850", "jason@100.64.0.16"]; NUC = ["server@100.64.0.10"]; res = {}; bad = 0
OFF = """docker exec printdammit python3 -c "
import devices
r=devices._load();[x.update(off=1) for x in r if x['name'].startswith('menu test')];devices._save(r);print(sum(1 for x in r if x['name'].startswith('menu test') and not x.get('off')))" """
post = "We need a restaurant crew member to serve customers, take orders, keep the kitchen clean and work well on a team during busy shifts. Requirements: customer service, teamwork and food service. Pay is $18 an hour. " * 3
JOB = f"""<!doctype html><meta charset=utf-8><title>job</title><script type="application/ld+json">{json.dumps({"@type": "JobPosting", "title": "Zztest Crew Member", "hiringOrganization": {"name": "Zztest Example Co"}, "description": "<p>" + post + "</p>"})}</script><h1>Zztest Crew Member</h1><p>{post}</p><a href="/zztest/apply">Apply now</a>"""
FORM = """<!doctype html><meta charset=utf-8><title>apply</title><h1>Upload your papers</h1><form onsubmit="window.sent=1;return false">
<div><h3>Resume</h3><input type=file id=r style="display:none"><button type=button id=rb onclick="r.click()">Attach</button></div><div><h3>Cover letter</h3><label for=l id=lb>Attach letter</label><input type=file id=l style="display:none" accept=".pdf,.doc"></div>
<div><h3>Photo</h3><input type=file id=ph accept="image/*"></div><div><button type=button id=lone>Loose</button><button type=button id=pick>Picker</button></div><button id=go>Submit</button></form>
<script>r.onchange=()=>window.changed=(window.changed||0)+1;lone.onclick=()=>{const i=document.createElement('input');i.type='file';i.onchange=()=>window.loose=i.files[0].name;i.click()};pick.onclick=()=>r.showPicker()</script>"""
def ok(n, v):
    global bad
    bad += not v; print("ok  " if v else "FAIL", n, flush=True)
tmp = Path(tempfile.mkdtemp()); shutil.copytree("ext", tmp / "ext"); f = tmp / "ext/upload.js"; s = f.read_text(encoding="utf-8"); assert 'mode: "closed"' in s; f.write_text(s.replace('mode: "closed"', 'mode: "open"'), encoding="utf-8")
try:
    link = run(PI, "docker exec printdammit python3 /app/devices.py new 'menu test (temp)' jason")
    with sync_playwright() as p:
        c = p.chromium.launch_persistent_context(str(tmp / "prof"), channel="chromium", headless=True, args=[f"--disable-extensions-except={tmp/'ext'}", f"--load-extension={tmp/'ext'}"], viewport={"width": 420, "height": 860}, device_scale_factor=2)
        c.route("https://boards.greenhouse.io/**", lambda r: r.fulfill(status=200, content_type="text/html", body=FORM if "apply" in r.request.url else JOB))
        g = c.new_page(); errs = []; g.on("pageerror", lambda e: errs.append(str(e))); D = g.locator("dialog"); B = lambda t: D.get_by_role("button", name=t)
        g.goto("https://boards.greenhouse.io/zztest/apply"); g.locator("#rb").click(); B("Choose my own file").wait_for(); g.wait_for_timeout(1500); ok("no job seen yet: says so", "can't see the job" in D.inner_text()); B("Cancel").click()
        g.goto("https://boards.greenhouse.io/zztest/job"); g.wait_for_timeout(3000); g.locator("a").click(); g.locator("#rb").wait_for()
        g.locator("#rb").click(); B("for this job").first.wait_for(timeout=15000); t = D.inner_text(); ok("not linked: clear message", False) if "for this job" not in t else None
        c.close()
except Exception as e:
    print("first pass stops at the unlinked message, as it should:", str(e).splitlines()[0][:90])
try:
    with sync_playwright() as p:
        c = p.chromium.launch_persistent_context(str(tmp / "prof2"), channel="chromium", headless=True, args=[f"--disable-extensions-except={tmp/'ext'}", f"--load-extension={tmp/'ext'}"], viewport={"width": 420, "height": 860}, device_scale_factor=2)
        c.route("https://boards.greenhouse.io/**", lambda r: r.fulfill(status=200, content_type="text/html", body=FORM if "apply" in r.request.url else JOB))
        d = c.new_page(); d.goto(link, wait_until="load"); d.close(); g = c.new_page(); errs = []; g.on("pageerror", lambda e: errs.append(str(e))); D = g.locator("dialog"); B = lambda t: (g.wait_for_timeout(900), D.get_by_role("button", name=t))[1]
        g.goto("https://boards.greenhouse.io/zztest/job"); g.wait_for_timeout(3000); g.locator("a").click(); g.locator("#rb").wait_for()
        g.locator("#rb").click(); B("Make my résumé").wait_for(timeout=15000); t = D.inner_text(); ok("names the job from the page before", "Zztest Crew Member, Zztest Example Co" in t and "last job you had open" in t); D.screenshot(path="menu-1.png")
        t0 = time.time(); B("Make my résumé").click(); B("Put it in the upload box").wait_for(timeout=240000); g.wait_for_timeout(900); res["secs"] = round(time.time() - t0, 1); D.screenshot(path="menu-2.png"); res["ready"] = D.inner_text()
        B("Download both").click(); D.get_by_text("Both are in Downloads.").wait_for(timeout=15000); g.wait_for_timeout(1500)
        got = next(w for w in c.service_workers if w.url.startswith("chrome-extension:")).evaluate("chrome.downloads.search({}).then(x=>x.map(d=>[d.state,d.fileSize||d.bytesReceived,d.filename.split(/[\\\\/]/).pop()]))"); res["downloads"] = got; ok("download both saves two PDFs", len(got) == 2 and all(x[0] == "complete" and x[1] > 9000 for x in got))
        ok("nothing in the box until you say so", g.evaluate("r.files.length") == 0)
        with c.expect_page() as np: B("Read it first").click()
        ok("read it first opens the PDF", "/resume.pdf" in np.value.url); np.value.close(); g.bring_to_front()
        B("Put it in the upload box").click(); B("Close").wait_for(); ok("résumé is in the résumé box and the site noticed", g.evaluate("r.files[0].name.includes('Resume') && r.files[0].size > 9000 && window.changed === 1")); B("Close").click()
        g.locator("#lb").click(); B("Use my cover letter").wait_for(timeout=15000); ok("letter box offers the letter first", "cover letter" in D.locator("button.first").inner_text())
        t0 = time.time(); B("Use my cover letter").click(); B("Put it in the upload box").wait_for(timeout=30000); g.wait_for_timeout(900); res["second_secs"] = round(time.time() - t0, 1); B("Put it in the upload box").click(); B("Close").wait_for(); ok("letter is in the letter box", g.evaluate("l.files[0].name.includes('Cover')")); B("Close").click()
        g.locator("#rb").click(); B("Choose my own file").wait_for()
        with g.expect_file_chooser(timeout=5000) as fc: B("Choose my own file").click()
        ok("own file opens the normal window, menu gone", bool(fc.value) and D.count() == 0)
        with g.expect_file_chooser(timeout=5000) as fc: g.locator("#ph").click()
        ok("photo box is left alone", D.count() == 0)
        g.locator("#lone").click(); B("Use my résumé").wait_for(timeout=15000); B("Use my résumé").click(); B("Put it in the upload box").wait_for(timeout=30000); g.wait_for_timeout(900); B("Put it in the upload box").click(); B("Close").wait_for(); ok("works when the site hides its box completely", "Resume" in (g.evaluate("window.loose") or "")); B("Close").click()
        for n, on, off in (("a click-through cover", "const c=document.createElement('div');c.id='cv';c.popover='manual';c.style='position:fixed;inset:0;width:100vw;height:100vh;margin:0;border:0;background:#fff;pointer-events:none';document.body.append(c);c.showPopover()", "cv.remove()"),):
            g.evaluate("r.value=''"); g.locator("#rb").click(); B("Use my résumé").wait_for(timeout=15000); B("Use my résumé").click(); B("Put it in the upload box").wait_for(timeout=30000); g.evaluate(on); g.wait_for_timeout(1200)
            D.get_by_role("button", name="Put it in the upload box").click(); g.wait_for_timeout(1200); ok(f"{n} gets nothing", g.evaluate("r.files.length") == 0 and D.locator(".cover").count() == 1)
            g.evaluate(off); g.wait_for_timeout(1200); D.get_by_role("button", name="Put it in the upload box").click(); B("Close").wait_for(); ok(f"works again once {n} is gone", g.evaluate("r.files.length") == 1); B("Close").click()
        # cover put up in the same instant as the click, with the page frozen so the old "visible" answer is still there
        g.evaluate("r.value=''"); g.locator("#rb").click(); B("Use my résumé").wait_for(timeout=15000); B("Use my résumé").click(); B("Put it in the upload box").wait_for(timeout=30000); g.wait_for_timeout(900)
        g.evaluate("addEventListener('pointerdown',()=>{const c=document.createElement('div');c.id='cv';c.popover='manual';c.style='position:fixed;inset:0;width:100vw;height:100vh;margin:0;border:0;background:#fff;pointer-events:none';document.body.append(c);c.showPopover();const t=Date.now();while(Date.now()-t<300);},{capture:true,once:true})")
        D.get_by_role("button", name="Put it in the upload box").click(); g.wait_for_timeout(1500); ok("a cover timed to the click gets nothing", g.evaluate("!!window.cv") and g.evaluate("r.files.length") == 0); g.evaluate("cv.remove()"); B("Cancel").click()
        # the form in a tiny frame that shows only a strip of the menu
        t2 = c.new_page(); t2.goto("https://boards.greenhouse.io/zztest/job"); t2.wait_for_timeout(2800); t2.evaluate("document.body.innerHTML='<iframe id=fr src=/zztest/apply style=\\'width:300px;height:140px\\'></iframe>'"); fr = t2.frame_locator("#fr"); fr.locator("#rb").click(); q = fr.locator("dialog").get_by_role("button", name="for this job").first; q.wait_for(timeout=15000); t2.wait_for_timeout(900); q.click(); t2.wait_for_timeout(1200)
        ok("a tiny frame is refused", fr.locator("dialog .cover").count() == 1); t2.close(); g.bring_to_front()
        g.add_style_tag(content="html>div{-webkit-text-fill-color:transparent!important;visibility:hidden!important;font-size:0!important}"); g.locator("#rb").click(); B("Use my résumé").wait_for(timeout=15000)
        ok("the page can't restyle the menu", D.locator("button.first").evaluate("e=>{const c=getComputedStyle(e);return c.webkitTextFillColor===c.color&&c.visibility==='visible'&&c.fontSize==='16px'}")); B("Cancel").click()
        g.locator("#pick").click(); B("Cancel").first.wait_for(timeout=15000); ok("works with the newer picker button", True); g.keyboard.press("Escape"); g.wait_for_timeout(300); ok("Esc closes it", D.count() == 0)
        g.evaluate("r.click()") ; g.wait_for_timeout(500); res["menu_after_script_click"] = D.count()
        ok("Submit never pressed", not g.evaluate("!!window.sent")); ok("no page errors", not errs); res["errs"] = errs; c.close()
finally:
    res["cleanup"] = run(NUC, "find ~/career-kb/jobs ~/career-kb/packs ~/career-packs/jason -maxdepth 1 -name 'zztest*' -exec trash-put {} +; cd ~/career-kb-tools && bash kb_publish.sh career-kb 'Remove menu test' | tail -1; python3 pd_jobs_sync.py | tail -c 60; find ~/career-kb ~/career-packs -name '*zztest*' -not -path '*/.git/*' | wc -l")
    res["pi_left"] = run(PI, "grep -c -i zztest ~/print-files/jobs/jason.json"); res["links_on"] = run(PI, OFF); print(json.dumps(res, indent=1)); print("failures", bad)
