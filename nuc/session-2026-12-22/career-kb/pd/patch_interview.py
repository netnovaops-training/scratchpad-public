#!/usr/bin/env python3
"""patch_interview.py (12-22): practice questions and work timeline on the My jobs card. Run in ~/print-dammit; safe to run twice."""
import shutil, sys
from pathlib import Path
B = Path.home() / "archive-pd/2026-12-22/pre-interview"; B.mkdir(parents=True, exist_ok=True)
E = {"jobs.py": [('    if path != "/api/jobs":\n        h.send(404', '''    if path == "/api/jobs/interview":   # practice questions + timeline, own file only (12-22)
        h.send(200, _load(DIR / f"{me}-interview.json", {}))
        return True
    m = re.fullmatch(r"/api/jobs/(practice|timeline)\\.pdf", path)
    if m and (DIR / me / f"{m[1]}.pdf").is_file():
        h.xh = [*getattr(h, "xh", ()), ("Content-Disposition", f'{"attachment" if save else "inline"}; filename="{"Interview-Practice" if m[1] == "practice" else "Work-Timeline"}.pdf"')]
        h.send(200, (DIR / me / f"{m[1]}.pdf").read_bytes(), "application/pdf")
        return True
    if path != "/api/jobs":\n        h.send(404''')],
 "static/index.html": [('<details class="banner jbleads" hidden>', '<details class="banner jbiv" hidden><summary>&#127908; Practice for an interview</summary><div></div></details><details class="banner jbtl" hidden><summary>&#128198; My work timeline</summary><div></div></details><details class="banner jbleads" hidden>'),
   ('/jobs.css?v=jb1222d', '/jobs.css?v=iv1222'), ('/jobs.js?v=jb1222d', '/jobs.js?v=iv1222')],
 "static/jobs.js": [('  fetch("/api/jobs", {headers: {"X-Requested-With": "printdammit"}}).then(r => r.ok ? r.json() : null).then(d => {\n    if (!d) return;', '''  // 12-22 Practice for an interview + My work timeline (NUC interview.py). Examples are proven lines only.
  const ivBox = box.querySelector(".jbiv"), tlBox = box.querySelector(".jbtl");
  const pdfs = k => `<div class="apbtns"><a class="go" href="/api/jobs/${k}.pdf" target="_blank" rel="noopener">Read the PDF</a><a class="go" href="/api/jobs/${k}.pdf?save=1" download>Download the PDF</a></div>`;
  let iv = null, kind = "", grp = "";
  function drawIv() {
    const groups = [...new Set(iv.questions.map(q => q.for))], qs = iv.questions.filter(q => (!kind || q.kind === kind) && (!grp || q.for === grp));
    const chip = (attr, v, on, label) => `<button class="chip" type="button" data-${attr}="${esc(v)}" aria-pressed="${on}">${esc(label)}</button>`;
    ivBox.querySelector("div").innerHTML = `<p>Say each answer out loud: what was happening, your job, what you did, how it ended.</p>
      <div class="jbmarks" role="group" aria-label="Kind of question">${[["", "All"], ["soft", "Soft skills"], ["hard", "Hard skills"]].map(([v, l]) => chip("kind", v, kind === v, l)).join("")}</div>
      <div class="jbmarks" role="group" aria-label="Kind of job">${[["", "All jobs"], ...groups.map(g => [g, g])].map(([v, l]) => chip("grp", v, grp === v, l)).join("")}</div>
      ${qs.map(q => `<details class="apmore2"><summary>${esc(q.q)}</summary><p>They check: ${esc(q.checks)}.</p><p>${esc(q.know)}</p>${q.examples.length ? q.examples.map(x => `<p class="jbex"><b>Your example:</b> ${esc(x.text)} <span class="meta">(${esc(x.where)})</span></p>`).join("") : `<p class="jbex"><b>Your example:</b> nothing on file yet. Think of a true one before you go.</p>`}<p class="meta">Asked on <a href="${esc(q.source)}" target="_blank" rel="noopener noreferrer">${esc(new URL(q.source).hostname)}</a></p></details>`).join("") || "<p>No questions of that kind for that job. Pick another.</p>"}
      ${iv.stories.length ? `<h3>True stories to tell</h3><p class="meta">AI tools helped with this work. Say so if they ask, and be ready to explain each step.</p>` + iv.stories.map(s => `<details class="apmore2"><summary>${esc(s.title)}</summary><p class="meta">${esc(s.when)}</p><p><b>What was happening:</b> ${esc(s.situation)}</p><p><b>What was done:</b> ${esc(s.action)}</p><p><b>How it ended:</b> ${esc(s.result)}</p></details>`).join("") : ""}
      ${iv.past.length ? `<details class="apmore2"><summary>Interviews in your email (only you see this)</summary><ul>${iv.past.map(([w, x]) => `<li>${esc(w)}: ${esc(x)}</li>`).join("")}</ul></details>` : ""}${pdfs("practice")}`;
  }
  ivBox.addEventListener("click", e => { const b = e.target.closest("[data-kind],[data-grp]"); if (!b) return; const a = "kind" in b.dataset ? "kind" : "grp", v = b.dataset[a]; if (a === "kind") kind = v; else grp = v; drawIv(); ivBox.querySelector(`[data-${a}="${CSS.escape(v)}"]`)?.focus(); });
  fetch("/api/jobs/interview", {headers: {"X-Requested-With": "printdammit"}}).then(r => r.ok ? r.json() : null).then(d => {
    if (!d?.questions) return;
    iv = d; ivBox.hidden = tlBox.hidden = false; drawIv();
    const part = (k, h) => { const r = d.timeline.filter(x => x.kind === k); return r.length ? `<h3>${h}</h3><dl class="jbline">${r.map(x => `<dt>${esc(x.label)}</dt><dd>${esc(x.what)}</dd>`).join("")}</dl>` : ""; };
    tlBox.querySelector("div").innerHTML = part("home lab", "Independent IT projects") + (d.builds.rows.length ? `<h3>Build logs on GitHub, ${esc(d.builds.at)}</h3><ul>${d.builds.rows.map(b => `<li><a href="https://${esc(b.link)}" target="_blank" rel="noopener noreferrer">${esc(b.name)}</a>: ${b.runs.toLocaleString()} automatic checks, ${b.passed.toLocaleString()} passed${b.releases ? `, ${b.releases} releases` : ""}</li>`).join("")}</ul>` : "") + part("work", "Jobs") + part("school", "School and certificates") + pdfs("timeline");
  }).catch(() => {});
  fetch("/api/jobs", {headers: {"X-Requested-With": "printdammit"}}).then(r => r.ok ? r.json() : null).then(d => {\n    if (!d) return;''')],
 "static/jobs.css": [("#jobs .apbtns button.go{cursor:pointer;font-family:inherit}", "#jobs .apbtns button.go{cursor:pointer;font-family:inherit}\n#jobs .jbiv .jbmarks{grid-template-columns:repeat(auto-fit,minmax(min(100%,110px),1fr))}\n#jobs .jbiv h3,#jobs .jbtl h3{margin:18px 0 4px;font-size:18px}\n#jobs .jbiv p{margin:6px 0;overflow-wrap:anywhere}\n#jobs .jbiv .apmore2{color:var(--ink);border-top:1px solid var(--line)}\n#jobs .jbiv a:not(.go),#jobs .jbtl a:not(.go){color:var(--bolt)}\n#jobs .jbline{margin:0}\n#jobs .jbline dt{font-weight:700;margin-top:10px}\n#jobs .jbline dd{margin:0;overflow-wrap:anywhere}\n#jobs .jbtl ul{padding-inline-start:20px}#jobs .jbtl li{margin:6px 0}")]}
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
