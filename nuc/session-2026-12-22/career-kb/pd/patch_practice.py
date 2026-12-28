#!/usr/bin/env python3
"""patch_practice.py (12-22, Jason): the interview practice box shows only once a job is marked "Got an interview", opened on that kind of job. Its examples now go into the resume and letter instead. Run in ~/print-dammit; safe to run twice."""
import sys
from pathlib import Path
E = {"static/jobs.js": [
 ("iv = d; ivBox.hidden = tlBox.hidden = false; drawIv();", "iv = d; tlBox.hidden = false; showPractice();"),
 ("  let iv = null, kind = \"\", grp = \"\";", """  let iv = null, kind = "", grp = "";
  function showPractice() {   // only for a job with an interview; its own kind of questions first
    const j = all.find(x => x.mark === "interview"); ivBox.hidden = !iv || !j; if (ivBox.hidden) return;
    const G = [...new Set(iv.questions.map(q => q.for))], t = j.title; grp = G.find(g => (/cyber/i.test(g) && /secur|cyber|\\bsoc\\b/i.test(t)) || (/^AV/.test(g) && /\\bav\\b|audio|field|cabl/i.test(t)) || (/^System/i.test(g) && /system|server|linux|network|admin/i.test(t)) || (/help/i.test(g) && /help|support|desk|\\bit\\b/i.test(t))) || "";
    ivBox.querySelector("summary").textContent = `🎤 Practice for ${j.title}, ${j.company}`; drawIv();
  }"""),
 ("j.mark = mark; draw();", "j.mark = mark; draw(); showPractice();"),
 ("draw(); helper(d.me);", "draw(); helper(d.me); showPractice();")],
 "static/index.html": [("/jobs.js?v=he1222", "/jobs.js?v=pr1222")]}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times: {a[:60]!r}")
        s = s.replace(a, b)
    Path(f).write_text(s, encoding="utf-8")
print("patched")
