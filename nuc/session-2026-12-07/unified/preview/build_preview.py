"""build_preview.py - write data.js for the one-ticket-app preview (P2-UI-one-ticket-app-beta part 2/7, 2026-12-07).

Usage: py -3 build_preview.py        (run in this folder)
Reads sample.json (real rows + tickets 1060/1071/1080 dumped from the NUC with progress_page.rows() and
case_page.case(), secret-scanned clean, prompt and session links removed) and report-sample.json (the garden demo's
T-1060 tag data + panel list), adds SAMPLE six-badge results (marked sample: real ones come from Result lines in
part 5), and writes data.js = window.DATA. No network, no NUC access.
OUTCOME 2026-12-07: preview builds; shots by shoot_preview.py. Round 3 adds extra.json (perf, ai_text).
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
data = json.loads((HERE / "sample.json").read_text(encoding="utf-8"))
data["report"] = json.loads((HERE / "report-sample.json").read_text(encoding="utf-8"))
# SAMPLE badges, written from each ticket's own text so they read true; replaced by Result lines in part 5.
data["results"] = {
    "1080": [
        {"k": "good", "text": "pat is back on the tailnet and answers on port 8790"},
        {"k": "good", "text": "Printer alerts resume on their own after a pause"},
        {"k": "bad", "text": "Nothing warned for 9 hours while pat was offline"},
        {"k": "bad", "text": "Alerts were paused by hand and never turned back on"},
        {"k": "left", "text": "No check that pat comes back after a power cut"},
    ],
    "1060": [
        {"k": "good", "text": "Invite routes work again on the live sign-in"},
        {"k": "bad", "text": "Invites returned 404 from 11-28 to 12-02"},
        {"k": "left", "text": "/logout page and the guest guards are still missing"},
        {"k": "left", "text": "5 auth tests still fail"},
    ],
}
data["resultsSample"] = True
# Picture pools per card colour (Jason 12-07: keep the old pictures, add more so the colours pop):
# the garden set img/<num>.jpg by role + the GPU set img/g-<role>-N.jpg (art/gen_art.py, RealVisXL, local).
pool = {}
for x in data["report"]["corp"]:
    if x.get("role") in ("down", "up", "work", "finish", "sky"):
        pool.setdefault(x["role"], []).append(f"img/{x['num']}.jpg")
for f in sorted((HERE / "img").glob("g-*.jpg")):
    pool.setdefault(f.stem.split("-")[1], []).append(f"img/{f.name}")
data["pool"] = pool
# Round 3 (12-07): extra.json = per-ticket Lighthouse entry (perf) and the full ticket file (ai_text) for the sample
# tickets, dumped on the NUC by extra_dump.py (tickets_perf mapping), gitleaks clean. Missing = "no speed check yet".
ex = HERE / "extra.json"
data["extra"] = json.loads(ex.read_text(encoding="utf-8")) if ex.exists() else {}
# SAMPLE question showing the five answer icons (Jason 12-07). Real questions mark options the same way:
# "a) text [good][nist]; b) text [meh]; c) text [clown]". "recommended" with no mark counts as [good].
data["cases"]["1071"]["questions"].append({"q": "SAMPLE (preview only): how should the stale-balance alarm warn you? "
    "a) one mail a day with the age of the balance, recommended [good][nist]; b) keep five mails a day [bad]; "
    "c) a badge on the money page only [meh]; d) turn off the bank check to silence it [risk]; "
    "e) stop warning and never tell anyone [clown]", "a": ""})
data["cases"]["1071"]["questions"].append({"q": "SAMPLE (preview only), topic icons: how do we fix the bank link? "
    "a) re-link it yourself at SimpleFIN, recommended [good][hand][fast]; b) a script re-links it every night [auto][slow]; "
    "c) pay for a second bank feed [cost][undo]; d) ask the bank's support line [ask][later]; e) export a CSV by hand each month [hand][backup][lock]; "
    "f) delete the account from the budget [oneway][free]", "a": ""})
(HERE / "data.js").write_text("window.DATA = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";\n",
                              encoding="utf-8")
print("wrote data.js", len(data["rows"]), "rows,", len(data["cases"]), "tickets")
