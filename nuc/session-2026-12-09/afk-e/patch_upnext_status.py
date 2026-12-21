"""patch_upnext_status.py (12-09 afk e): /home "Up next" shows each ticket's status word under its number.

Why: the card lists In Progress, Closing and Next tickets in work order with only "#9" and the title, so Jason can't
tell which one he already started (run c idea 16).
Changes (data + 1 render line + 1 CSS line, no new colours or fonts):
  learning-src/home_v2.py       todo_summary(): each item gets "status" ("In progress" / "Closing" / "Next")
                                only when the list mixes statuses; none for the fallback pick (Open)
  learning-src/test_home_v2.py  the work-order test checks the words
  web/public/wall/home.js       todo(): <small> with the word inside the .tn number column
  web/public/wall/home.css      .todo .tn small: own line, the card's quiet ink
Usage (on the NUC):  python3 patch_upnext_status.py LEARNING_SRC WALL_DIR [--apply]
  without --apply it patches the files in place in the dirs given (use copies to test);
  with --apply it first writes <file>.bak-upnextstatus-20261209 next to each one.
"""
import shutil
import sys
from pathlib import Path

src, wall = Path(sys.argv[1]), Path(sys.argv[2])
apply = "--apply" in sys.argv
EDITS = [
    (src / "home_v2.py",
     '''                      "href": f"/tickets/#t/{no}" if no.isdigit() else "/tickets/"})''',
     '''                      "href": f"/tickets/#t/{no}" if no.isdigit() else "/tickets/",
                      # 12-09: the status word under the number, only when the list mixes them (4x "In progress"
                      # said nothing and cost title width on a phone; Open = the fallback pick, no word)
                      **({"status": WORD[f["Status"]]} if mixed and f.get("Status") in WORD else {})})'''),
    (src / "home_v2.py",
     '''    first = []
    for t in now[:4]:''',
     '''    first = []
    mixed = len({t["fields"].get("Status") for t in now[:4]}) > 1
    for t in now[:4]:'''),
    (src / "home_v2.py",
     '''    rank = {"In Progress": 0, "Closing": 1, "Next": 2}''',
     '''    rank = {"In Progress": 0, "Closing": 1, "Next": 2}
    WORD = {"In Progress": "In progress", "Closing": "Closing", "Next": "Next"}   # same words as /tickets/'''),
    (src / "test_home_v2.py",
     '''        self.assertEqual(r["first"][1], {"label": "#7", "detail": "Lock the door", "href": "/tickets/#t/7"})''',
     '''        self.assertEqual(r["first"][1], {"label": "#7", "detail": "Lock the door", "href": "/tickets/#t/7",
                                         "status": "Next"})
        self.assertEqual(r["first"][0]["status"], "In progress")

    def test_status_word_only_when_mixed(self):
        r = self.run_with([self.t("P2-UI-a", "In Progress", "5"), self.t("P1-SEC-b", "In Progress", "7")])
        self.assertEqual([i.get("status") for i in r["first"]], [None, None])'''),
    (wall / "home.js",
     '''          a.append(el("span", "tn", it.label), el("span", "tt", val(it.detail))); li.append(a); ul.append(li);''',
     '''          const tn = el("span", "tn", it.label);
          if (it.status) tn.append(el("small", null, it.status));   // 12-09: In progress / Closing / Next
          a.append(tn, el("span", "tt", val(it.detail))); li.append(a); ul.append(li);'''),
    (wall / "home.css",
     '''.todo .tt { overflow-wrap: anywhere; }''',
     '''.todo .tt { overflow-wrap: anywhere; }
.todo .tn small { display: block; font: 400 .75rem/1.3 "Atkinson Hyperlegible", sans-serif; color: var(--ink-3); }'''),
]

texts = {}
for path, old, new in EDITS:
    s = texts.get(path) or path.read_text()
    if s.count(old) != 1:
        sys.exit(f"STOP: {path.name}: expected text found {s.count(old)}x; nothing written")
    texts[path] = s.replace(old, new)
for path, s in texts.items():
    if apply:
        shutil.copy2(path, path.with_name(path.name + ".bak-upnextstatus-20261209"))
    path.write_text(s)
    print("patched", path)
