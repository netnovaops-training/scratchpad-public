#!/usr/bin/env python3
"""patch_chrome.py (12-22, Jason: the phone shortcut should link Chrome). From the installed app, links to Chrome go through this phone's own private link,
so Chrome is signed in too. The app already knows that link (its manifest start_url). Run in ~/print-dammit; safe to run twice."""
import sys
from pathlib import Path
E = {"static/jobs.js": [("""{ opener.href = `intent://${location.host}${location.pathname}?view=jobs#Intent;scheme=https;package=com.android.chrome;end`; opener.removeAttribute("target"); }""",
"""{
    const toChrome = path => `intent://${location.host}${path}#Intent;scheme=https;package=com.android.chrome;end`, link = box.querySelector(".jbchrome");
    opener.href = toChrome(location.pathname + "?view=jobs"); opener.removeAttribute("target");
    fetch("/manifest.webmanifest", {cache: "no-store"}).then(r => r.json()).then(m => { if (!/^\\/d\\/[\\w-]{40,60}$/.test(m.start_url)) return; opener.href = toChrome(m.start_url + "?view=jobs"); link.href = toChrome(m.start_url); link.hidden = false; }).catch(() => {});
  }"""),
  ("""if (/Android/i.test(navigator.userAgent) && matchMedia("(display-mode: standalone)").matches)""", """if (/Android/i.test(navigator.userAgent) && (matchMedia("(display-mode: standalone)").matches || /SamsungBrowser|Firefox|EdgA|OPR/.test(navigator.userAgent)))""")],
 "static/index.html": [("""rel="noopener">Open my jobs in a new tab</a>""", """rel="noopener">Open my jobs in a new tab</a><a class="add jbchrome" hidden>Link Chrome on this phone</a>"""), ("/jobs.js?v=ab1222", "/jobs.js?v=ch1222"), ("/jobs.css?v=vw1222", "/jobs.css?v=ch1222"), ("/jobs.css?v=ch1222", "/jobs.css?v=ch1222b")],
 "static/jobs.css": [("#jobs>:not(h2):not(.jbopen){", "#jobs>:not(h2):not(.jbopen):not(.jbchrome){"), ("html[data-view=jobs] #jobs .jbopen{", "html[data-view=jobs] #jobs .jbopen,html[data-view=jobs] #jobs .jbchrome,#jobs .jbchrome[hidden]{"), ("#jobs .jbopen{box-sizing", "#jobs .jbopen,#jobs .jbchrome{box-sizing"), ("#jobs .jbback{margin:0 0 12px}", "#jobs .jbchrome{margin-top:12px}#jobs .jbback{margin:0 0 12px}")],
 "devices.py": [("""home.get(lookup(m[1], touch=False).get("who", ""), "/"))""", """home.get(lookup(m[1], touch=False).get("who", ""), "/") + ("?view=jobs" if h.path.partition("?")[2] == "view=jobs" else ""))""")]}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s or (b == "/jobs.css?v=ch1222" and "ch1222b" in s): continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times: {a[:60]!r}")
        s = s.replace(a, b)
    Path(f).write_text(s, encoding="utf-8")
print("patched")
