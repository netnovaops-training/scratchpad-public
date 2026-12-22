"""RVWAIT-12-21 (Jason typed into the boxes while the AI was still filling them and it got mixed up):
the form is locked (inert) behind a clear "Filling it in for you…" panel until the read is done; "Read it again"
re-runs the AI on the same saved picture/words."""
import shutil
B = "/home/user/archive-pd/2026-12-21/"
p = "/home/user/print-dammit/camread.py"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "camread.py.before-rvwait")
a = '''    if path == "/api/cam/read":
        if job["stage"] in ("ocr",) and job["pages"]:'''
b = '''    if path == "/api/cam/read":
        if req.get("again") and job["stage"] == "done":   # RVWAIT-12-21: Read it again (same picture / words)
            for k in ("raw", "d", "msg", "saved"):
                job.pop(k, None)
            job.update(stage="waiting", kind=kind, action=action)
            threading.Thread(target=_read, args=(job,), daemon=True).start()
        elif job["stage"] in ("ocr",) and job["pages"]:'''
assert s.count(a) == 1; s = s.replace(a, b); open(p, "w", encoding="utf-8").write(s)

p = "/home/user/print-dammit/static/cam.js"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "cam.js.before-rvwait")
R = [
 ('    <div class="rvbody"><form class="rvform" autocomplete="off">',
  '    <div class="rvwait" role="status"><span class="spin" aria-hidden="true"></span><strong>Filling it in for you…</strong>'
  '<span>Please wait. The boxes unlock when it\'s done, then you can fix anything.</span></div>\n'
  '    <div class="rvbody"><form class="rvform" autocomplete="off">'),
 ('<button type="button" class="link rvquit">Start over</button>',
  '<button type="button" class="go rvagain">&#8635; Read it again</button><button type="button" class="link rvquit">Start over</button>'),
 ('      fill(j.d, true); done = true; F.classList.remove("busy");',
  '      fill(j.d, true); done = true; F.classList.remove("busy"); F.inert = false; R.querySelector(".rvwait").hidden = true;'),
 ('    R.querySelectorAll(".rvbar .go.rvsave,.rvbar .go.rvprint").forEach(b => b.disabled = true); F.classList.add("busy");',
  '    R.querySelectorAll(".rvbar .go.rvsave,.rvbar .go.rvprint,.rvbar .go.rvagain").forEach(b => b.disabled = true); F.classList.add("busy");\n'
  '    F.inert = true; R.querySelector(".rvwait").hidden = false;   // RVWAIT-12-21'),
 ('    else if (t.classList.contains("rvquit")) {',
  '    else if (t.classList.contains("rvagain")) {   // RVWAIT-12-21\n'
  '      if (touched.size && !confirm("Read it again? Your changes will be replaced.")) return;\n'
  '      const id = RJ.id, cam = !!RJ.camera; t.disabled = true;\n'
  '      const r = await fetch("/api/cam/read", {method: "POST", headers: J, body: JSON.stringify({job: id, again: true, kind: D?.kind, action: RJ.action})}).catch(() => null);\n'
  '      if (!r || !r.ok) { t.disabled = false; stat.textContent = "That scan is gone. Start a new one."; return; }\n'
  '      review(id, cam);\n'
  '    }\n'
  '    else if (t.classList.contains("rvquit")) {'),
]
for a, b in R:
    assert s.count(a) == 1, a[:70]; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
p = "/home/user/print-dammit/static/find.css"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "find.css.before-rvwait")
s += ("\n/* RVWAIT-12-21 */ #review .rvwait{display:flex;flex-direction:column;align-items:center;gap:6px;text-align:center;"
      "padding:16px;margin:0 0 12px;border-radius:16px;background:var(--lilac);border:2px solid var(--btn-edge);color:var(--ink);font-size:17px}"
      " #review .rvwait[hidden]{display:none} #review .rvwait strong{font-size:20px}"
      " #review .rvwait .spin{width:34px;height:34px;border-radius:50%;border:4px solid var(--line);border-top-color:var(--bolt);animation:rvspin 1s linear infinite}"
      " @keyframes rvspin{to{transform:rotate(360deg)}}"
      " @media (prefers-reduced-motion:reduce){#review .rvwait .spin{animation-duration:3s}}"
      " #review .rvform[inert]{opacity:.6}\n")
open(p, "w", encoding="utf-8").write(s); print("ok")
