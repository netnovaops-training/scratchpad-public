#!/usr/bin/env python3
"""patch_button.py (12-22): browser button hand-over, resume styles, and phone share/save on the My jobs card. Run in ~/print-dammit; safe to run twice."""
import shutil, sys
from pathlib import Path
B = Path.home() / "archive-pd/2026-12-22/pre-button"; B.mkdir(parents=True, exist_ok=True)
E = {"jobs.py": [
 ('    h.send(200, {"me": me, "leads": leads,', '''    prof, sty = _load(DIR / f"{me}-profile.json", {}), _load(DIR / "style.json", {}).get(me, {})   # browser button + resume style (12-22)
    h.send(200, {"me": me, "profile": prof, "style": sty, "leads": leads,'''),
 ('    m = re.fullmatch(r"/api/jobs/(practice|timeline)\\.pdf", path)', '''    m = re.fullmatch(r"/api/jobs/style-(classic|margin|band|path|dense)\\.pdf", path)
    if m and (DIR / me / "styles" / f"{m[1]}.pdf").is_file():
        h.send(200, (DIR / me / "styles" / f"{m[1]}.pdf").read_bytes(), "application/pdf")
        return True
    m = re.fullmatch(r"/api/jobs/(practice|timeline)\\.pdf", path)'''),
 ('def post(h, b, email):\n', '''def style(h, b, email):
    """The resume look this person picked. The NUC reads it within 15 minutes and redoes the open resumes."""
    me, s, c = EMAIL.get(email or ""), b.get("style"), b.get("color") or ""
    if not me or s not in ("classic", "margin", "band", "path", "dense") or c not in ("", "navy", "teal", "forest", "plum", "brick", "slate"):
        h.send(400, {"error": "Pick one of the styles."})
        return
    with LOCK:
        f = DIR / "style.json"
        d = _load(f, {})
        d[me] = {"style": s, "color": c}
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d))
        tmp.replace(f)
    h.send(200, {"ok": True})


def post(h, b, email):
''')],
 "app.py": [('        return not origin or urlparse(origin).netloc == self.headers.get("Host", "")', '''        if origin == "chrome-extension://glnndecnkcpklagljbhinhiofciiffeb" and urlparse(self.path).path == "/api/jobs/ask":   # 12-22: our own Job helper panel, this one path only
            return True
        return not origin or urlparse(origin).netloc == self.headers.get("Host", "")'''),
  ('if path in ("/api/jobs/mark", "/api/jobs/ask"):', 'if path in ("/api/jobs/mark", "/api/jobs/ask", "/api/jobs/style"):'),
  ('500 if path.endswith("mark") else 60000', '60000 if path.endswith("ask") else 500'),
  ('(jobs.post if path.endswith("mark") else jobs.ask)(self,', '{"mark": jobs.post, "ask": jobs.ask, "style": jobs.style}[path.rsplit("/", 1)[1]](self,')],
 "static/index.html": [('<details class="banner jbiv" hidden>', '<details class="banner jbst" hidden><summary>&#127912; R&eacute;sum&eacute; style</summary><div></div></details><details class="banner jbiv" hidden>'),
  ("      const r = await fetch('/api/text', {method:'POST'", '''      const sh = JSON.parse(raw), words = sh.text || '';   // 12-22: a job description or an Indeed / LinkedIn share as words
      if (window.pdJobText && words.length > 500 && /responsibilit|qualificat|requirement|experience|apply/i.test(words) && confirm('This looks like a job description. Make a résumé and cover letter for it?\\n\\nCancel = just print it.')) { await c.delete(req); window.pdJobText({title: sh.title || '', text: words, link: link || ''}); continue; }
      const r = await fetch('/api/text', {method:'POST\''''),
  ('/jobs.css?v=iv1222', '/jobs.css?v=bt1222'), ('/jobs.js?v=iv1222', '/jobs.js?v=bt1222')],
 "static/jobs.js": [
  ('''        <a class="go" href="/api/jobs/${esc(j.id)}/resume.docx" download>Word résumé</a>
''', '''        <a class="go" href="/api/jobs/${esc(j.id)}/resume.docx" download>Word résumé</a>
        ${navigator.canShare ? `<button class="go" type="button" data-send>Send files to an app</button>` : ""}<button class="go" type="button" data-save>Save both to this ${/Android|iPhone|iPad/i.test(navigator.userAgent) ? "phone" : "computer"}</button>
'''),
  ('    const b = e.target.closest("[data-mark]"); if (!b) return;', '''    const f = e.target.closest("[data-send],[data-save]");   // 12-22: attach from the phone
    if (f) {
      const x = all.find(x => x.id === f.closest(".jb").dataset.id);
      if ("save" in f.dataset) { saveBoth(x.id); say.textContent = "Saved. On the job form tap Upload or Attach, then pick them from Recent or Downloads."; return; }
      f.disabled = true;
      try { const fs = await filesOf(x.id); if (!navigator.canShare({files: fs})) throw new Error("no"); await navigator.share({files: fs, title: `${x.title}, ${x.company}`}); }
      catch (err) { if (err?.name === "NotAllowedError") say.textContent = "Ready now. Tap Send files to an app once more."; else if (err?.name !== "AbortError") say.textContent = "This phone can't send files that way. Tap Save both instead."; }
      f.disabled = false; return;
    }
    const b = e.target.closest("[data-mark]"); if (!b) return;'''),
  ('  const card = j => `<article class="ap jb"', '''  const kept = {};
  async function filesOf(id) {   // both PDFs with the names an employer sees
    return kept[id] ||= await Promise.all(["resume", "cover"].map(async k => { const r = await fetch(`/api/jobs/${id}/${k}.pdf?save=1`); if (!r.ok) throw new Error("gone");
      return new File([await r.blob()], (r.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || k + ".pdf", {type: "application/pdf"}); })).catch(e => { delete kept[id]; throw e; });
  }
  const saveBoth = id => ["cover", "resume"].forEach((k, i) => setTimeout(() => { const a = document.createElement("a"); a.href = `/api/jobs/${id}/${k}.pdf?save=1`; a.download = ""; document.body.append(a); a.click(); a.remove(); }, i * 1200));
  const card = j => `<article class="ap jb"'''),
  ('all = d.jobs; all.sort((a, b) => (b.id === fresh.id) - (a.id === fresh.id)); first = fresh.id; draw(); fs.textContent = `Ready: ${fresh.title}, ${fresh.company}. The résumé and letter are in your Downloads.`;',
   'all = d.jobs; all.sort((a, b) => (b.id === fresh.id) - (a.id === fresh.id)); first = fresh.id; draw(); fs.textContent = `Ready: ${fresh.title}, ${fresh.company}. Fit: ${fresh.match}%. The résumé and letter are in your Downloads.`;'),
  ('  form.addEventListener("submit", async e => {', '''  // Words of a posting: shared from a phone app.
  window.pdJobText = j => { box.hidden = false; form.closest("details").open = true; for (const k of ["link", "title", "company", "text"]) form.elements[k].value = /^https:/.test(j[k] || "") || k !== "link" ? String(j[k] || "").slice(0, {link: 400, title: 100, company: 60, text: 12000}[k]) : "";
    box.scrollIntoView({block: "start"}); if (form.elements.title.value && form.elements.company.value) form.requestSubmit(); else fs.textContent = "Fill in the job title and company, then tap the button."; };
  form.addEventListener("submit", async e => {'''),
  ('    all = d.jobs; leads = d.leads || []; box.hidden = false; draw();', '''    all = d.jobs; leads = d.leads || []; box.hidden = false; draw();
    const st = box.querySelector(".jbst"), S = [["classic", "Classic", "Times New Roman. Safe everywhere."], ["margin", "Side labels", "Section names sit in the left margin, so they are easy to find."], ["band", "Color band", "Your name on a solid band across the top."], ["path", "Career path", "Your jobs hang on one line, newest first."], ["dense", "Full detail", "The most facts on one page. Skills in two columns."]], C = ["navy", "teal", "forest", "plum", "brick", "slate"];
    let cur = {style: d.style?.style || "classic", color: d.style?.color || ""}; st.hidden = false;
    const drawSt = msg => { st.querySelector("div").innerHTML = S.map(([k, n, w]) => `<div class="jbsty"><b>${n}</b><p>${w}</p><div class="apbtns"><a class="go" href="/api/jobs/style-${k}.pdf" target="_blank" rel="noopener">See it</a><button class="go" type="button" data-style="${k}" aria-pressed="${cur.style === k}">${cur.style === k ? "✓ Using this" : "Use this"}</button></div></div>`).join("")
      + (cur.style === "classic" ? "" : `<p><b>Color</b></p><div class="jbmarks" role="group" aria-label="Color">${["", ...C].map(c => `<button class="chip" type="button" data-color="${c}" aria-pressed="${cur.color === c}">${c ? c[0].toUpperCase() + c.slice(1) : "Its own"}</button>`).join("")}</div>`) + `<p class="meta" role="status" aria-live="polite">${msg || ""}</p>`; };
    drawSt();
    st.addEventListener("click", async e => { const b = e.target.closest("[data-style],[data-color]"); if (!b) return; const next = "style" in b.dataset ? {...cur, style: b.dataset.style} : {...cur, color: b.dataset.color};
      const r = await fetch("/api/jobs/style", {method: "POST", headers: {"X-Requested-With": "printdammit", "Content-Type": "application/json"}, body: JSON.stringify(next)}).catch(() => null);
      if (r?.ok) cur = next; drawSt(r?.ok ? "Saved. Your open résumés change within 15 minutes. New ones use it right away after that." : "That did not save. Tap it again."); });''')],
 "static/jobs.css": [("#jobs .jbline{margin:0}", "#jobs .jbline{margin:0}\n#jobs .jbsty{border-top:1px solid var(--line);padding:12px 0}#jobs .jbsty p{margin:4px 0}#jobs .jbst .go[aria-pressed=true]{background:var(--bolt);border-color:var(--bolt);color:#fff}")]}
new = {}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times, nothing changed: {a[:70]!r}")
        s = s.replace(a, b)
    new[f] = s
for f, s in new.items():
    if not (B / Path(f).name).exists(): shutil.copy2(f, B / Path(f).name)
    Path(f).write_text(s, encoding="utf-8")
print("patched", list(new))
