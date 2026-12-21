#!/usr/bin/env python3
"""test_report_data.py LIB_DIR CLOSED_DIR - tests for report_data.py (ticket report, step 2, 2026-12-07).

Synthetic tickets cover the JSON shape, the evidence mapping and the secret-scan gate; the writer runs into a temp
folder (never tickets/report-data); gitleaks runs for real in Docker on one clean and one planted file. Then every
real closed ticket in CLOSED_DIR must build with no error. Fake secrets are built at run time from random bytes, so
this file holds no secret-shaped text. PASS/FAIL per case; exit 1 on any FAIL.
"""
import importlib
import json
import pathlib
import secrets
import string
import sys
import tempfile

sys.path.insert(0, sys.argv[1])
rd = importlib.import_module("report_data")
rt = importlib.import_module("report_tags")
fails = 0


def check(label, ok):
    """Print PASS/FAIL for one case and count failures."""
    global fails
    print(("PASS " if ok else "FAIL ") + label)
    fails += not ok


def fake_token():
    """A GitHub-token-shaped random string, made now (never stored in this file)."""
    return "gh" + "p_" + "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(36))


TICKET = """# P2-UI-sample

- **Status:** Verified
- **ID:** 4242
- **Title:** Sample ticket for the writer

## History

- Created: 2026-12-01
- Review: (2026-12-01 09:00) Looked at the logs, nothing yet
- Review: (2026-12-01 09:20) Mount raced the network at boot. Added a wait #troubleshoot
  outcome: Cause found
  log: mount error 115
- Review: (2026-12-01 14:05) Refused DOCTYPE before parsing #security (14m)
  severity: Medium
  where: build_gallery.py
- Review: (2026-12-02 10:00) Cached the packs #speed (10m)
  metric: seconds to build
  before: 9.1
  after: 3.2
- Review: (2026-12-02 10:30) Rewrote the template #fix
  script: index.template.html
  lines: +212 / -64
- Review: (2026-12-03) Read the print docs #brainstorm
  helped: explained the cut-off
- Closed: (2026-12-03) done
"""
FIELDS = {"ID": "4242", "Title": "Sample ticket for the writer"}

rep, s = rd.build("P2-UI-sample", TICKET, FIELDS)
check("id from the ID field", rep["id"] == "T-4242")
check("closed date from the Closed line", rep["closedIso"] == "2026-12-03" and rep["closed"] == "3 Dec 2026")
check("every tag has a seg with min, tok, items", set(rep["segs"]) == set(rt.TAGS)
      and all(set(v) == {"min", "tok", "items"} for v in rep["segs"].values()))
check("tok is None (not logged), never 0", all(v["tok"] is None for v in rep["segs"].values()))
ts = rep["segs"]["troubleshoot"]["items"][0]
check("troubleshoot: gap minutes 20, outcome and log kept", ts["min"] == 20 and ts["outcome"] == "Cause found"
      and ts["log"] == "mount error 115")
check("title is the first sentence", ts["title"] == "Mount raced the network at boot")
sec = rep["segs"]["security"]["items"][0]
check("security: typed 14m, severity -> sev, missing ref -> none", sec["min"] == 14 and sec["sev"] == "Medium"
      and sec["ref"] == "none" and sec["where"] == "build_gallery.py")
spd = rep["segs"]["speed"]["items"][0]
check("speed: gain 65% from before/after", spd["gain"] == 65 and spd["before"] == "9.1")
fx = rep["segs"]["fix"]["items"][0]
check("fix: script -> where, lines kept, gap 30 min", fx["where"] == "index.template.html"
      and fx["lines"] == "+212 / -64" and fx["min"] == 30)
bs = rep["segs"]["brainstorm"]["items"][0]
check("brainstorm: date-only line is 'not logged' (None)", bs["min"] is None and bs["helped"] == "explained the cut-off")
check("untagged lines stay out of segs and logs", rep["counts"]["untagged"] == 1 and len(rep["logs"]) == 5)
check("logs carry weekday + time", rep["logs"][0] == {"k": "troubleshoot", "ts": "Tue 09:20",
      "text": "Mount raced the network at boot", "line": 11})
check("sessions: Tue AM, Tue PM, Wed (date-only lines make none)", rep["sessions"] == ["Tue AM", "Tue PM", "Wed"])
check("seg minutes add up", rep["segs"]["troubleshoot"]["min"] == 20 and rep["counts"]["logged_min"] == 74)

# the in-process gate names the History line, never the value
tok = fake_token()
bad = TICKET.replace("Rewrote the template #fix", f"Rewrote the template with {tok} #fix")
r2, _ = rd.build("P2-UI-sample", bad, FIELDS)
try:
    rd.scan_report("P2-UI-sample", r2)
    check("scan gate stops a token in a History line", False)
except rd.ScanError as e:
    check("scan gate stops a token in a History line", "line 21" in str(e) and tok not in str(e))
try:
    rd.scan_report("P2-UI-sample", rep)
    check("scan gate passes a clean report", True)
except rd.ScanError:
    check("scan gate passes a clean report", False)

# a speed diff outside the repo is refused
try:
    rd.build("P2-UI-sample", TICKET.replace("  after: 3.2", "  after: 3.2\n  diff: ../../etc/passwd.diff"), FIELDS)
    check("speed diff outside the repo is refused", False)
except rt.TagError as e:
    check("speed diff outside the repo is refused", "inside the repo" in str(e))

# writer: temp folder, idempotent, gitleaks for real
with tempfile.TemporaryDirectory() as td:
    rd.OUT_DIR = pathlib.Path(td)
    p1 = rd.write("P2-UI-sample", rep, use_gitleaks=False)
    b1 = p1.read_bytes()
    p2 = rd.write("P2-UI-sample", rep, use_gitleaks=False)
    check("re-running gives byte-identical JSON", p2.read_bytes() == b1 and json.loads(b1)["id"] == "T-4242")
    check("no temp files left", sorted(x.name for x in pathlib.Path(td).iterdir()) == ["P2-UI-sample.json"])
    p3 = rd.write("P2-UI-sample", rep, use_gitleaks=True)
    check("gitleaks passes the clean report and it is written", p3.exists())
    planted = json.loads(json.dumps(rep))
    planted["logs"][0]["text"] = "token " + fake_token()      # gate 1 bypassed on purpose: test gate 2 alone
    try:
        rd.write("P2-UI-sampleleak", planted, use_gitleaks=True)
        check("gitleaks stops a planted token, nothing written", False)
    except rd.ScanError as e:
        left = sorted(x.name for x in pathlib.Path(td).iterdir())
        check("gitleaks stops a planted token, nothing written", "gitleaks" in str(e)
              and left == ["P2-UI-sample.json"] and "ghp_" not in str(e))

# every real closed ticket builds (none tagged yet, so all segs are empty)
lib = importlib.import_module("tickets_lib")
n = errs = 0
for f in sorted(pathlib.Path(sys.argv[2]).glob("P*.md")):
    t = lib.read(f.stem)
    try:
        r, _ = rd.build(f.stem, t["text"], t["fields"])
        rd.scan_report(f.stem, r)
        n += 1
    except (rt.TagError, rd.ScanError) as e:
        errs += 1
        print("   ", e)
check(f"all {n + errs} real closed tickets build and pass the scan", errs == 0 and n > 100)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
