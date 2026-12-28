#!/usr/bin/env python3
"""patch_view.py (12-22, Jason: jobs in their own browser tab, not on the Print Dammit page; clear the open applications). Run in ~/print-dammit; safe to run twice."""
import shutil, sys
from pathlib import Path
B = Path.home() / "archive-pd/2026-12-22/pre-view"; B.mkdir(parents=True, exist_ok=True)
E = {"jobs.py": [('MARKS = ("applied", "interview", "skipped", "")', 'MARKS = ("applied", "interview", "skipped", "cleared", "")'),
  ('def post(h, b, email):\n    me, jid, mark', '''def clear(h, b, email):
    """Clear every job that has no applied / interview mark, or bring the cleared ones back. Nothing is deleted."""
    me, back = EMAIL.get(email or ""), b.get("all") == "restore"
    if not me or b.get("all") not in ("clear", "restore"):
        h.send(400, {"error": "bad request"})
        return
    n = 0
    with LOCK:
        d = _load(STATUS, {})
        m = d.setdefault(me, {})
        for j in _jobs(me):
            old = m.get(j["id"], {}).get("mark", "")
            if (back and old == "cleared") or (not back and old not in ("applied", "interview", "cleared")):
                m[j["id"]] = {"mark": "" if back else "cleared", "at": int(time.time())}
                n += 1
        tmp = STATUS.with_suffix(".tmp")
        tmp.write_text(json.dumps(d))
        tmp.replace(STATUS)
    h.send(200, {"ok": True, "changed": n})


def post(h, b, email):
    if b.get("all"):
        clear(h, b, email)
        return
    me, jid, mark''')],
 "static/index.html": [('aria-label="My jobs" hidden><h2>&#128188; My jobs</h2>', 'aria-label="My jobs" hidden><h2>&#128188; My jobs</h2><a class="add jbopen" href="?view=jobs" target="_blank" rel="noopener">Open my jobs in a new tab</a><p class="jbback"><a href="?">Back to Print Dammit</a></p>'),
  ('<script>/* 12-21: who + device kind', '<script>if (new URLSearchParams(location.search).get("view") === "jobs") { document.documentElement.dataset.view = "jobs"; document.title = "My jobs"; }</script>\n<script>/* 12-21: who + device kind'),
  ('/jobs.js?v=ink1222', '/jobs.js?v=vw1222'), ('/jobs.css?v=bt1222', '/jobs.css?v=vw1222')],
 "static/jobs.js": [('  const list = box.querySelector(".jbl"),', '''  // 12-22: jobs live in their own browser tab. An installed app would keep the link inside itself, so on Android it asks for Chrome by name.
  const opener = box.querySelector(".jbopen"), toJobs = () => { document.documentElement.dataset.view = "jobs"; document.title = "My jobs"; };
  if (/Android/i.test(navigator.userAgent) && matchMedia("(display-mode: standalone)").matches) { opener.href = `intent://${location.host}${location.pathname}?view=jobs#Intent;scheme=https;package=com.android.chrome;end`; opener.removeAttribute("target"); }
  let showCleared = false;
  const list = box.querySelector(".jbl"),'''),
  ('window.pdJobLink = url => { box.hidden = false;', 'window.pdJobLink = url => { toJobs(); box.hidden = false;'), ('window.pdJobText = j => { box.hidden = false;', 'window.pdJobText = j => { toJobs(); box.hidden = false;'),
  ('    const rows = [...all].sort(', '    const gone = all.filter(j => j.mark === "cleared").length, open = all.filter(j => !["cleared", "applied", "interview"].includes(j.mark)).length;\n    const rows = all.filter(j => showCleared ? j.mark === "cleared" : j.mark !== "cleared").sort('),
  ('No jobs ready yet. New ones are looked for every day.</p>`;', 'Your list is empty. Open a job in your browser and press Job helper, or share it here.</p>`;\n    list.insertAdjacentHTML("beforeend", `<div class="jbmarks">${!showCleared && open ? `<button class="chip" type="button" data-all="clear">Clear this list</button>` : ""}${gone ? `<button class="chip" type="button" data-all="show">${showCleared ? "Back to my list" : `See cleared jobs (${gone})`}</button>` : ""}${showCleared && gone ? `<button class="chip" type="button" data-all="restore">Bring them all back</button>` : ""}</div>`);'),
  ('    if (e.target === more) { limit += 10; draw(); return; }', '''    if (e.target === more) { limit += 10; draw(); return; }
    const w = e.target.closest("[data-all]");
    if (w) {
      if (w.dataset.all === "show") { showCleared = !showCleared; draw(); return; }
      const r = await fetch("/api/jobs/mark", {method: "POST", headers: {"X-Requested-With": "printdammit", "Content-Type": "application/json"}, body: JSON.stringify({all: w.dataset.all})}).catch(() => null);
      if (!r?.ok) { say.textContent = "That did not work. Tap it again."; return; }
      const j = await r.json(), d = await fetch("/api/jobs", {headers: {"X-Requested-With": "printdammit"}}).then(r => r.json()); all = d.jobs; showCleared = false; draw(); say.textContent = w.dataset.all === "clear" ? `Cleared ${j.changed}. You can bring them back.` : `${j.changed} are back.`; return;
    }''')],
 "static/jobs.css": [("#jobs .jbline{margin:0}\n", """#jobs .jbline{margin:0}
/* 12-22: on the Print Dammit page only the button shows; the jobs tab shows only jobs */
html:not([data-view=jobs]) #jobs>:not(h2):not(.jbopen){display:none!important}
html[data-view=jobs] main>:not(header):not(#jobs),html[data-view=jobs] #jobs .jbopen{display:none!important}
#jobs .jbopen{box-sizing:border-box;text-align:center;text-decoration:none}
#jobs .jbback{margin:0 0 12px}#jobs .jbback a{display:inline-flex;align-items:center;min-height:44px;color:var(--bolt);font-weight:700}
""")]}
new = {}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times, nothing changed: {a[:60]!r}")
        s = s.replace(a, b)
    new[f] = s
for f, s in new.items():
    if not (B / Path(f).name).exists(): shutil.copy2(f, B / Path(f).name)
    Path(f).write_text(s, encoding="utf-8")
print("patched", list(new))
