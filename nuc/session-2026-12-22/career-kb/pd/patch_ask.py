"""patch_ask.py (12-22): the "Make a resume for a job I found" form on My jobs + its POST route."""
import shutil
from pathlib import Path
PD = Path.home() / "print-dammit"; BK = Path.home() / "archive-pd/2026-12-22"
def ed(rel, *subs):
    p = PD / rel; shutil.copy2(p, BK / (p.name + ".before-ask")); t = p.read_text(encoding="utf-8")
    for a, b in subs:
        assert t.count(a) == 1, (a[:60], t.count(a)); t = t.replace(a, b)
    p.write_text(t, encoding="utf-8")
ed("app.py", ('        if path == "/api/jobs/mark":', '        if path in ("/api/jobs/mark", "/api/jobs/ask"):'), ('''min(int(self.headers.get("Content-Length") or 0), 500))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            jobs.post(self''', '''min(int(self.headers.get("Content-Length") or 0), 500 if path.endswith("mark") else 60000))) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            (jobs.post if path.endswith("mark") else jobs.ask)(self'''))
ed("static/index.html", ('<h2>&#128188; My jobs</h2>', '''<h2>&#128188; My jobs</h2>
<details class="banner"><summary>&#10133; Make a r&eacute;sum&eacute; for a job I found</summary>
<form class="jbask"><label>Job title<input name="title" maxlength="100" required></label><label>Company<input name="company" maxlength="60" required></label>
<label>Link to the job (if you have it)<input name="link" type="url" maxlength="400" placeholder="https://"></label>
<label>Paste the whole job description<textarea name="text" maxlength="12000" required minlength="80"></textarea></label>
<button class="go">Make my r&eacute;sum&eacute; and letter</button><p class="meta" role="status" aria-live="polite"></p></form></details>'''),
   ("/jobs.js?v=jb1222", "/jobs.js?v=jb1222b"), ("/jobs.css?v=jb1222", "/jobs.css?v=jb1222b"))
print("patched")
