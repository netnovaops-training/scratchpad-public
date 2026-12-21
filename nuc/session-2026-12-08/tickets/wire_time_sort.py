r"""wire_time_sort.py - Tickets app: sort and filter by time (2026-12-09).

Jason: "Also add a sort/filter by time" -> answers: Tickets app list; both effort (how long) and date made/updated.
Effort was already there (sort "Time left, shortest first" + Quick/Break/Planned/Project chips, 12-07), so this adds
DATES:
  backend  ~/learning-src/old/progress_page.py rows(): "made" and "upd" (YYYY-MM-DD) per ticket.
           made = the "Created:" line when there is one (59 of ~1000 tickets), else the earliest date in the file;
           upd  = the latest date in the file that is not in the future (deadlines like 2027-01-06 are skipped).
           File times are useless: a bulk edit touched 913 files on 12-06. The 12-06 "Draft by the local model"
           stamp is ignored for the same reason.
  app      ~/nuc-homelab/tickets-app/preview/app.js: sorts "Recently updated first", "Newest made first",
           "Oldest made first"; a "Last updated" chip row (Today / Last 7 days / Last 30 days / Older), one at a
           time, remembered with the other filters, counted on the Filter button, reset by Clear. Cards show
           "updated <date>" (or "made <date>") next to the number when a date sort or filter is on.
Run on the NUC: python3 wire_time_sort.py   (backs up both files; every anchor checked once).
"""
from pathlib import Path
import shutil
import time

H = Path.home()
PP = H / "learning-src/old/progress_page.py"
AJ = H / "nuc-homelab/tickets-app/preview/app.js"
STAMP = time.strftime("%Y%m%d-%H%M")


def sub(src, old, new, label):
    assert src.count(old) == 1, f"{label}: anchor found {src.count(old)} times"
    return src.replace(old, new)


# ---------------------------------------------------------------- backend
p = PP.read_text()
if '"upd":' not in p:
    p = sub(p, "def _fixed(tid):", r'''# 2026-12-09 (Jason: "sort/filter by time", dates part). Dates come from the ticket TEXT: a bulk edit set the file
# time of 913 tickets to 12-06, and only 59 have a "Created:" line. Skipped: the 12-06 local-model draft stamp and
# future dates (deadlines). A heuristic: an old date quoted in the Issue can make "made" earlier than the ticket.
DATE_RE = re.compile(r"\b(20\d\d-[01]\d-[0-3]\d)\b")
CREATED_RE = re.compile(r"^- (?:\*\*)?Created:?(?:\*\*)?:?\s*\(?(20\d\d-[01]\d-[0-3]\d)", re.M)


def dates(t):
    """(made, upd) as YYYY-MM-DD, '' when the ticket has no date at all."""
    today = time.strftime("%Y-%m-%d")
    text = "\n".join(ln for ln in t["text"].splitlines() if "Draft by the local model" not in ln)
    ds = sorted(d for d in DATE_RE.findall(text) if d <= today)
    m = CREATED_RE.search(text)
    made = m.group(1) if m else (ds[0] if ds else "")
    return made, (ds[-1] if ds else made)


def _fixed(tid):''', "dates()")
    p = sub(p, '        bud, left = budget(t)\n', '        bud, left = budget(t)\n        made, upd = dates(t)\n', "rows dates")
    p = sub(p, '"qopen": sum(1 for q in t["questions"] if not q.get("a")),',
            '"qopen": sum(1 for q in t["questions"] if not q.get("a")), "made": made, "upd": upd,', "row fields")
    if "\nimport time\n" not in p:
        p = sub(p, "import threading\n", "import threading\nimport time\n", "import time")
    shutil.copy2(PP, PP.with_name(PP.name + f".bak-timesort-{STAMP}"))
    PP.write_text(p)
    print("backend wired")

# ---------------------------------------------------------------- app
a = AJ.read_text()
if "WHEN =" not in a:
    a = sub(a, '["id","Newest first"]];',
            '["id","Newest first"],\n  ["upd","Recently updated first"],["made","Newest made first"],["old","Oldest made first"]];   // 12-09 time sorts\n'
            '// 12-09 (Jason: "sort/filter by time"): "Last updated" chips, one at a time; age in days from row.upd (YYYY-MM-DD).\n'
            'const WHEN = [["today","Today"],["week","Last 7 days"],["month","Last 30 days"],["older","Older"]];\n'
            'const ageDays = s => s ? Math.floor((Date.now() - new Date(s + "T12:00:00")) / 864e5) : 1e9;\n'
            'const whenOk = (x, w) => { const d = ageDays(x.upd); return w === "today" ? d <= 0 : w === "week" ? d <= 7 : w === "month" ? d <= 30 : d > 30; };',
            "SORTS")
    a = sub(a, 'sort:"left", q:"", more:40 };', 'sort:"left", when:"", q:"", more:40 };', "S")
    a = sub(a, 'if (["left","sec","pri","id"].includes(f.sort)) S.sort = f.sort;',
            'if (["left","sec","pri","id","upd","made","old"].includes(f.sort)) S.sort = f.sort;\n'
            '  if (WHEN.some(([k]) => k === f.when)) S.when = f.when;', "load")
    a = sub(a, 'hasQ:S.hasQ, sort:S.sort})', 'hasQ:S.hasQ, sort:S.sort, when:S.when})', "save")
    a = sub(a, '  if (S.hasQ) r = r.filter(x => x.qopen > 0);\n',
            '  if (S.hasQ) r = r.filter(x => x.qopen > 0);\n  if (S.when) r = r.filter(x => whenOk(x, S.when));\n', "filter")
    a = sub(a, 'sec: x => -(x.sec||0), pri: x => -(x.pri||0), id: x => -x.id}[S.sort];',
            'sec: x => -(x.sec||0), pri: x => -(x.pri||0), id: x => -x.id,\n'
            '    upd: x => ageDays(x.upd), made: x => ageDays(x.made), old: x => x.made ? -ageDays(x.made) : 1e9}[S.sort];', "sort keys")
    a = sub(a, '(S.sort !== "left" ? 1 : 0);', '(S.sort !== "left" ? 1 : 0) + (S.when ? 1 : 0);', "count")
    a = sub(a, 'k2:`No. ${x.id}, security ${x.sec ?? "-"}`,',
            'k2:`No. ${x.id}, security ${x.sec ?? "-"}${dateNote(x)}`,', "card date")
    a = sub(a, "const parts = x =>",
            '// 12-09: the date the current time sort/filter is about, on the card (nothing when no date sort/filter is on).\n'
            'const dateNote = x => { const made = S.sort === "made" || S.sort === "old", d = made ? x.made : x.upd;\n'
            '  return (made || S.sort === "upd" || S.when) && d ? `, ${made ? "made" : "updated"} ${when(d + "T12:00:00")}` : ""; };\n'
            "const parts = x =>", "dateNote")
    a = sub(a, '    <label class="field"><span>Sort</span>',
            '    <h3>Last updated</h3><div class="chips">${WHEN.map(([k,l]) => `<button type="button" class="chip" data-when="${k}" aria-pressed="${S.when===k}">${l}</button>`).join("")}</div>\n'
            '    <label class="field"><span>Sort</span>', "sheet chips")
    a = sub(a, '  else if ("hasq" in t.dataset) {',
            '  else if (t.dataset.when) { S.when = S.when === t.dataset.when ? "" : t.dataset.when; S.more = 40; drawFilter(); drawList(); }\n'
            '  else if ("hasq" in t.dataset) {', "click")
    a = sub(a, 'S.size.clear(); S.hasQ = false; S.sort = "left";', 'S.size.clear(); S.hasQ = false; S.sort = "left"; S.when = "";', "clear")
    shutil.copy2(AJ, AJ.with_name(AJ.name + f".bak-timesort-{STAMP}"))
    AJ.write_text(a)
    print("app wired")
