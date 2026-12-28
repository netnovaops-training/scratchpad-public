#!/usr/bin/env python3
"""patch_helper.py (12-22, Jason): My jobs asks the browser if Job helper is installed AND working. Yes: the page's own form is hidden. No: the form shows, with install steps
on a computer. Phones always keep the form. Run in ~/print-dammit; safe to run twice."""
import sys
from pathlib import Path
E = {"static/index.html": [
 ('<details class="banner"><summary>&#10133; Make a r&eacute;sum&eacute; for a job I found</summary>', '<p class="meta jbon" role="status" hidden></p><details class="banner jbget" hidden><summary>&#129513; <span>Install Job helper</span></summary><p>It makes your r&eacute;sum&eacute; and letter right on the job site.</p><ol><li>Open a new tab, type <b>chrome://extensions</b> and press Enter.</li><li class="jbnew">Turn on <b>Developer mode</b> at the top right.</li><li class="jbnew">Press <b>Load unpacked</b> and pick the folder <b>C:\\Projects\\job-helper</b>.</li><li class="jbold">Press the round arrow on Job helper.</li><li>Come back here and refresh. This box goes away when it works.</li></ol></details>\n<details class="banner jbform"><summary>&#10133; Make a r&eacute;sum&eacute; for a job I found</summary>'),
 ("/jobs.js?v=dl1222", "/jobs.js?v=he1222")],
"static/jobs.js": [
 ('''  // A job link shared from another app''', '''  // 12-22: is Job helper here and working? here.js in the add-on answers only after it has reached Print Dammit as this person.
  const fbox = box.querySelector(".jbform"), getHelper = box.querySelector(".jbget"), onLine = box.querySelector(".jbon"), NEED = 1.5;
  function helper(me) {
    if (me !== "jason" || /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent)) return;   // Chrome on a phone can't run add-ons
    const busy = () => fbox.open || [...form.elements].some(x => x.value && x.name);
    let done = false; const settle = a => {
      if (done) return; done = true; const old = a && parseFloat(a.version) < NEED, ok = a?.working && !old;
      if (ok) { if (!busy()) fbox.hidden = true; onLine.textContent = `Job helper ${a.version} is on. Open a job and press its icon, or the site's upload button.`; onLine.hidden = false; return; }
      if (a && !old) { onLine.textContent = "Job helper is installed but could not reach Print Dammit. Refresh this page. The form below still works."; onLine.hidden = false; return; }
      getHelper.hidden = false; getHelper.querySelector("span").textContent = old ? "Update Job helper" : "Install Job helper"; for (const x of getHelper.querySelectorAll(old ? ".jbnew" : ".jbold")) x.hidden = true;
    };
    addEventListener("message", e => { if (e.source === window && e.origin === location.origin && e.data?.pdHelper === "answer") settle(e.data); });
    postMessage({pdHelper: "ask"}, location.origin); setTimeout(settle, 4000);
  }
  // A job link shared from another app'''),
 ("window.pdJobLink = url => { toJobs(); box.hidden = false;", "window.pdJobLink = url => { toJobs(); box.hidden = false; fbox.hidden = false;"),
 ("window.pdJobText = j => { toJobs(); box.hidden = false;", "window.pdJobText = j => { toJobs(); box.hidden = false; fbox.hidden = false;"),
 ("all = d.jobs; leads = d.leads || []; box.hidden = false; draw();", "all = d.jobs; leads = d.leads || []; box.hidden = false; draw(); helper(d.me);")]}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times: {a[:60]!r}")
        s = s.replace(a, b)
    Path(f).write_text(s, encoding="utf-8")
print("patched")
