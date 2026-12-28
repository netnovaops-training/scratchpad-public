"""patch_link.py (12-22): share a job link into Print Dammit -> My jobs makes the resume and letter instead of printing the page."""
import shutil
from pathlib import Path
p = Path.home() / "print-dammit/static/index.html"; shutil.copy2(p, Path.home() / "archive-pd/2026-12-22/index.html.before-link"); t = p.read_text(encoding="utf-8")
for a, b in (("""    if (new URL(req.url).pathname === '/shared/text') {
""", """    if (new URL(req.url).pathname === '/shared/text') {
      const raw = await res.clone().text(), link = (JSON.parse(raw).url || JSON.parse(raw).text || '').match(/https:\\/\\/[^\\s<>"]+/)?.[0];
      if (link && window.pdJobLink && /indeed\\.com|linkedin\\.com\\/(jobs|comm\\/jobs)|greenhouse\\.io|lever\\.co|myworkdayjobs|usajobs\\.gov|governmentjobs|ziprecruiter|glassdoor|smartrecruiters|ashbyhq|icims|remotive|remoteok|jobicy|\\/(jobs?|careers?)\\b/i.test(link)
          && confirm('This looks like a job. Make a résumé and cover letter for it?\\n\\nCancel = just print the page.')) { await c.delete(req); window.pdJobLink(link); continue; }
"""), (' required minlength="80"></textarea>', '></textarea>'), ('name="title" maxlength="100" required', 'name="title" maxlength="100"'), ('name="company" maxlength="60" required', 'name="company" maxlength="60"'),
             ("Link to the job (if you have it)", "Link to the job. Often this is all I need"), ("Paste the whole job description", "If the link doesn&rsquo;t work, paste the job description"), ("/jobs.js?v=jb1222b", "/jobs.js?v=jb1222c")):
    assert t.count(a) == 1, (a[:60], t.count(a)); t = t.replace(a, b)
# link first, then the rest
i = t.index('<label>Link to the job.'); k = t.index('</label>', i) + 8; lab = t[i:k]; t = t[:i] + t[k:]; t = t.replace('<form class="jbask">', '<form class="jbask">' + lab, 1)
p.write_text(t, encoding="utf-8"); print("patched")
