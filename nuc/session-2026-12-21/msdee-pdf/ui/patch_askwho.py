"""ASKWHO-12-21 (Jason's screenshot: his question was answered "I'm so sorry, Mom"): the bridge hands the PC who
asked (Mom / Jason / Casey). Example questions are everyday ones per person, not odd file names (README, syllabus)."""
import shutil
p = "/home/user/print-dammit/bridge.py"; s = open(p, encoding="utf-8").read()
shutil.copy(p, "/home/user/archive-pd/2026-12-21/bridge.py.before-askwho")
R = [
 ('        row = c.execute("select id, q, pages from asks where status=\'pending\' order by id limit 1").fetchone()',
  '        row = c.execute("select id, q, pages, email from asks where status=\'pending\' order by id limit 1").fetchone()'),
 ('        h.send(200, {"id": row["id"], "q": row["q"], "pages": pages})',
  '        who = {"Zanetta": "Casey"}.get(find.NAME.get(row["email"] or "", "Mom"), find.NAME.get(row["email"] or "", "Mom"))   # ASKWHO-12-21\n'
  '        h.send(200, {"id": row["id"], "q": row["q"], "pages": pages, "who": who})'),
 ('def ideas(email):\n    """Example questions from the person\'s own newest papers (ASKIDEAS-12-21)."""\n',
  'EVERYDAY = {   # ASKWHO-12-21: plain everyday examples (Jason\'s list), per person\n'
  '    "Mom": ["Do I have an appointment with Voc Rehab?", "Where is the VA office for DAV?", "When is the next MLK food giveaway?"],\n'
  '    "Jason": ["Did Aliante Casino reply about a job?", "When is my next VA appointment?", "How do I apply for food stamps?"],\n'
  '    "Zanetta": ["When is my next appointment?", "What did Mom send me?", "How do I make spaghetti?"]}\n\n\n'
  'def ideas(email):\n    """Everyday example questions for this person (ASKWHO-12-21; was: titles of newest papers)."""\n'
  '    return EVERYDAY.get(find.NAME.get(email or "", "Mom"), EVERYDAY["Mom"])\n\n\n'
  'def ideas_from_papers(email):\n    """Old ASKIDEAS-12-21: example questions from the person\'s own newest papers (kept, unused)."""\n'),
]
for a, b in R:
    assert s.count(a) == 1, a[:70]; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s); print("ok")
