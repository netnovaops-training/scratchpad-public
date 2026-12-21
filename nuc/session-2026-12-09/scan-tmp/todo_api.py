#!/usr/bin/env python3
"""todo_api.py - the /todo page: ONE unified to-do list, kept in a plain file (2026-11-16, v2).

Jason 11-16: "an actual webpage called to-do ... a unified to-do list as a caddy file rather than putting
them on Proton so that I can check them off. Make the list collapsible." Later the same day: broken down
by computer, project, then 2-hour sections; necessary / optional / cosmetic / wish list; a recommended
set and a difficulty on everything; time totals; a security score and a project score; questions saved
in the list so he answers them when he opens the item; each task something he can run with Claude later.

    the list   ~/nuc-homelab/TODO-ALL.md   (plain Markdown, in the nuc-homelab git repo, so it rides along
                                            with every backup: Kopia to the NAS, Kopia to the SSD, a plain
                                            copy on the SSD, a nightly pull to the PC)
    the page   https://example.org/todo/   (household sign-in, Jason only)

Caddy: `handle_path /todo/*` -> forward_auth -> reverse_proxy 127.0.0.1:8788. This service listens on
127.0.0.1 only and checks X-Auth-Email again on its own side (same pattern as receipts_api.py).
Kept running by todo_api_ensure.sh from cron (flock = one copy). After editing this file:
    pkill -f "[t]odo_api.py"; ~/learning-src/todo_api_ensure.sh &      (or wait 5 minutes for cron)
OUTCOME 2026-11-21 (T0069): inside ONE ssh command line that also names ~/learning-src/todo_api.py (cp, md5sum),
that pkill matches the ssh shell itself and kills it before the restart runs; the page was down about 2 minutes.
Run pkill as its own ssh call, then `setsid nohup ~/learning-src/todo_api_ensure.sh >/dev/null 2>&1 < /dev/null &`.

The file format is described at the top of todo_merge.py (which adds new findings and numbers them):

    ## NUC                       computer
    ### Sign-on                  project
    #### Section name            about one 2-hour block
    - [ ] **T0001** [P1][30m][security][necessary][easy][rec] Short title
      Where: / Found: / Do: ...
      Ask: a question for Jason
      Answer: what he typed on the page
      Note: his own note
      Done: 2026-11-17

The file is the truth; the page keeps nothing of its own except which sections you left open.

GET  /             the page
GET  /api/list     the parsed list as JSON
GET  /code/T0123   the item's analysis page (todo_analysis.build(), from earlier scans) + todo-code/T0123.md if any,
                   plain text (T0065, 2026-11-21; was the code file only, for ~100 items)
POST /api/toggle   {"id": "T0001", "done": true}
POST /api/answer   {"id": "T0001", "q": 0, "text": "..."}   q = which Ask line (0 = first); q = -1 = the Note
POST /api/add      {"title": "..."}  -> All / Inbox / Added from the page
POST /api/step     {"id": "T0001", "action": "done"} or {"id", "action": "undo", "step", "left", "expect"} (T0069 step 3)

T0069 (2026-11-21 autopilot): items may carry 5-minute steps (Steps: / Step: k/N / Left off: lines, owned by
todo_steps.py). /api/list gives each item "step" ({k, n, text, done} or null) and "left"; the page shows a
"step k/N" pill and a "Now:" line, and the filter "5-minute step" (kept in the URL as ?min=5) shows only
open items whose current step is open.

SCORES (worked out in the page from the open items, so they rise as boxes are ticked):
    Security  = 100 - (25 per open P1 security item, 8 per P2, 2 per P3), never below 0
    Working   = 100 - (open necessary non-security items: broken P1 20, P2 6, P3 2; other P1 10, P2 3, P3 1)
    Done %    = minutes of necessary work ticked / minutes of all necessary work

OUTCOME 2026-11-16: parser item count equals `grep -c "^- \\["` on the merged file; toggle, answer and
note were each checked on a copy (only the intended lines change; undoing them gives back the same file).

REVIEW 2026-11-16 evening (fixed here, each tested on a copy of the list):
  - every write now also holds ~/.todo-all.lock (fcntl), the same lock todo_merge.py takes, so a tick on the
    page during a merge can no longer be lost (before, only threads inside this one process were kept apart);
  - add() also counts numbers in "Also covers: Txxxx" lines, so a new item never reuses a folded item's number;
  - answer() finds Ask lines the same way parse() does (by the stripped text), so the q-th question on the
    page is always the q-th Ask in the file;
  - the Copy-prompt text names where todo_merge.py and the fragment format live;
  - a "Code: todo-code/T0123.md" line gets a "Show suggested code" button (GET /code/T0123, plain text);
    since 2026-11-21 (T0065) EVERY item gets a "Code: <status>" button, and "not started" items a Copy prompt;
  - times and Done: dates use Eastern time (TODO_TZ), not the NUC's UTC clock: a tick after 7 PM had tomorrow's date.
Checked and fine: a forged X-Auth-Email from outside gets the sign-in redirect (303), Caddy 2.11.4.
"""
import fcntl
import gzip
import json
import os
import re
import sys
import threading
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import todo_steps  # T0069: same folder; a bug there only hides the step pills, the list still loads
except Exception:  # noqa: BLE001
    todo_steps = None
try:
    import done_page              # T1068: the /done page; a broken module must not take /todo down with it
except Exception:
    done_page = None
try:
    from old import progress_page   # 12-08 moved to old/; v2 part 4 (2026-12-06): /progress bars; a broken module must not take /todo down
except Exception:
    progress_page = None
try:
    import tickets_app          # 2026-12-07: /tickets/beta/ preview (P2-UI-one-ticket-app-beta 2/8); broken = hidden
except Exception:
    tickets_app = None
try:
    import case_page              # v2 part 4b (2026-12-06): /t/<ID> case view; a broken module must not take /todo down
except Exception:
    case_page = None
try:
    import work_stats             # v2 part 4c: /stats roll-up + /work.js counters; broken = hidden, not down
except Exception:
    work_stats = None

PORT = 8788
ADMIN = "user1@example.com"
MAX_BODY = 8 * 1024
# 12-08 production switch (P2-UI-one-ticket-app-beta 8/8, Jason: "This is now going into production"): "app" = the
# ticket app is /tickets/ and the old pages live under /tickets/old/; "old" = as before. Rollback: "old" + restart.
LIVE = os.environ.get("TICKETS_LIVE", "app")   # 12-08 21:xx switched live (Jason: production)
_APP_FILES = {"/app.js", "/app.css", "/ticket.js", "/data.js", "/graphs.js"}
_APP_GET = re.compile(r"/(?:api/ticket/\d{1,6}(?:/pdf|/asks|/shares)?|api/shot/.+|img/[^/]+\.jpg)")
_APP_POST = re.compile(r"/api/(?:ticket/\d{1,6}/(?:answer|note|ask|rejudge|restore|share|unshare)|new)")


def live_route(path, method="GET"):
    """(path to handle, redirect or None, old?) for the LIVE switch. Only rewrites; never reads a file itself."""
    if path == "/beta/api/progress":   # the app asks for api/progress relative to itself (12-08: WAS ../api/progress)
        return "/api/progress", None, False
    # 12-09 TEMPORARY preview (tickets_app.handle_get /preview/): its API calls go to the same handlers as the live app
    if path == "/preview/api/progress":
        return "/api/progress", None, False
    if path.startswith("/preview/api/"):
        return "/beta" + path[len("/preview"):], None, False
    if LIVE != "app":
        return path, None, False
    if path == "/old":
        return path, "/tickets/old/", True
    if path.startswith("/old/"):
        return path[4:], None, True
    m = re.fullmatch(r"/t/(\d{1,6})/?", path)
    if m:
        return path, f"/tickets/#t/{m.group(1)}", False
    if path in ("/beta", "/beta/", "/progress", "/progress/", "/list", "/list/"):
        return path, "/tickets/", False
    if method == "GET" and (path in ("/", "/index.html")):
        return "/beta/", None, False
    if method == "GET" and (path in _APP_FILES or _APP_GET.fullmatch(path)):
        return "/beta" + path, None, False
    if method == "POST" and _APP_POST.fullmatch(path):
        return "/beta" + path, None, False
    return path, None, False
TZ = ZoneInfo(os.environ.get("TODO_TZ", "America/New_York"))

# ---- Data layer: the ticket system (2026-12-01) ---------------------------------------------------------------
# Jason 12-01 redid the ticket system: one file per ticket in ~/nuc-homelab/tickets/ named P1-SEC-short-slug, index
# TODO.md, CLI ~/nuc-homelab/bin/tickets.py. This block replaced the TODO-ALL.md parser; the page (HTML/JS below) and
# the HTTP handler are unchanged except the id pattern. Everything goes through tickets_lib (one lock, line edits).
# Retired with TODO-ALL.md: the step pill (/api/step answers 410) - steps now live as History lines.
import sys as _sys
_sys.path.insert(0, str(Path.home() / "nuc-homelab" / "bin"))
import tickets_lib as tl  # noqa: E402

ID_RE = tl.NAME_RE
CODE_DIR = Path.home() / "nuc-homelab" / "todo-code"     # suggested code per ticket: todo-code/<NAME>.md
CLS = ("necessary", "optional", "cosmetic", "wish")
LEVELS = ("easy", "medium", "hard")
DETAIL_KEYS = ("Status", "Target Device / Env", "Affected Files", "Issue", "Reproduction Steps", "Acceptance Criteria",
               "Plan", "Verification Gate", "Blocked by", "Default if unanswered")


def minutes(tag):
    """'30m' -> 30, '2h' -> 120, anything else -> 0."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([mh])", (tag or "").strip().lower())
    return int(float(m.group(1)) * (60 if m.group(2) == "h" else 1)) if m else 0


def _item(t):
    f = t["fields"]
    eff = [x.strip() for x in f.get("Effort / Need / Difficulty", "").split("/")]
    cat = t["name"].split("-")[1]
    note = next((h[6:] for h in reversed(t["history"]) if h.startswith("Note: ")), "")
    detail = [f"{k}: {f[k]}" for k in DETAIL_KEYS if f.get(k)] + [h for h in t["history"] if not h.startswith("Note: ")]
    return {"id": t["name"], "done": t["closed"], "pri": t["name"][:2], "time": eff[0] if eff else "",
            "min": minutes(eff[0] if eff else ""), "kind": tl.CATS[cat].lower(),
            "cls": next((x for x in eff if x in CLS), "necessary"), "level": next((x for x in eff if x in LEVELS),
                                                                                    "medium"),
            "rec": "recommended" in eff, "title": f.get("Title", t["name"]), "detail": detail,
            "qs": [{"q": q["q"], "a": q["a"]} for q in t["questions"]], "note": note, "step": None, "left": ""}


def read_list():
    """Tickets -> {"computers": [{"name", "projects": [{"name", "sections": [{"name", "items"}]}]}]} from Area."""
    comps = {}
    for t in tl.all_tickets(closed=True):
        area = [a.strip() for a in t["fields"].get("Area", "All / Inbox / Added").split(" / ")] + ["", "", ""]
        c, p, s = area[0] or "All", area[1] or "General", area[2] or "Tickets"
        comps.setdefault(c, {}).setdefault(p, {}).setdefault(s, []).append(_item(t))
    order = {"Now": 0, "NUC": 1, "PC": 2, "Pi": 3, "NAS": 4, "All": 5}
    out = [{"name": c, "projects": [{"name": p, "sections": [{"name": s, "items": sorted(items, key=lambda i: i["id"])}
                                                            for s, items in secs.items()]}
                                    for p, secs in projs.items()]}
           for c, projs in sorted(comps.items(), key=lambda kv: (order.get(kv[0], 9), kv[0]))]
    up = tl.INDEX.stat().st_mtime if tl.INDEX.exists() else 0
    return {"computers": out, "intro": ["Tickets: one file each in ~/nuc-homelab/tickets/ (index TODO.md). "
                                        "Names: P1-SEC-short-slug."],
            "updated": datetime.fromtimestamp(up, TZ).strftime("%b %d, %I:%M %p") if up else ""}


def toggle(item_id, done):
    """Tick = close as Verified (evidence: ticked on the page); untick = reopen. True if the ticket exists."""
    if not ID_RE.match(item_id or ""):
        return False
    try:
        if done:
            tl.close(item_id, "ticked on the /todo page by Jason")
        else:
            tl.reopen(item_id, "unticked on the /todo page by Jason")
        return True
    except tl.TicketError:
        return False


def answer(item_id, q, text):
    """Answer question q (0-based); q = -1 = Jason's free Note (a History line)."""
    if not ID_RE.match(item_id or ""):
        return False
    try:
        if q < 0:
            if text.strip():
                with tl.locked():
                    t = tl.read(item_id)
                    tl.write(t["path"], tl._add_history(t["text"], "Note: " + one_line(text)))
                    tl.build_index()
            return True
        return tl.answer(item_id, q, text)
    except tl.TicketError:
        return False


def step_action(item_id, body):
    return 410, {"error": "steps were retired with the old list; add a note instead"}


def add(title):
    """A ticket typed on the page: P2 OPS in Inbox (re-prioritise with tickets.py rename)."""
    try:
        return tl.new("P2", "OPS", one_line(title, 200), area="All / Inbox / Added from the page")
    except tl.TicketError:
        return None


def next_prompt(item_id):
    try:
        return 200, tl.prompt(item_id), "text/plain"
    except tl.TicketError:
        return 404, '{"error":"no such ticket"}', "application/json"


def questions_json():
    return 200, json.dumps(tl.questions()[:60])


def code_page(tid):
    """The ticket file itself, plus todo-code/<NAME>.md when there is one. Plain text."""
    try:
        md = tl.read(tid)["text"]
    except tl.TicketError:
        return 404, '{"error":"no such ticket"}', "application/json"
    f = CODE_DIR / (tid + ".md")
    if f.is_file():
        md += "\n---\n# Suggested code: todo-code/" + f.name + "\n\n" + f.read_text(encoding="utf-8", errors="replace")
    return 200, md, "text/plain"


def one_line(text, limit=1500):
    return re.sub(r"\s+", " ", text or "").strip()[:limit]



PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#f6f5f1" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#14181b" media="(prefers-color-scheme: dark)">
<title>Tickets</title>
<style>
:root{--bg:#f6f5f1;--card:#fff;--ink:#1d2327;--muted:#5a666e;--line:#d9d6cc;--accent:#2a6786;
  --bad:#b3261e;--warn:#8f5600;--good:#2f6b2f;--chip:#ebe8df;--sub:#faf9f5}
@media (prefers-color-scheme:dark){:root{--bg:#14181b;--card:#1d2327;--ink:#e8e6e1;--muted:#a3adb4;--line:#353e44;
  --accent:#7cc0de;--bad:#ff8a80;--warn:#ffc56b;--good:#9ad19a;--chip:#2a3238;--sub:#192024}}
*{box-sizing:border-box}
html{color-scheme:light dark;scroll-padding-top:6rem}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding:8px 12px}
h1{font-size:19px;margin:0}
#sum{color:var(--muted);font-size:13.5px}
#bar{height:6px;border-radius:3px;background:var(--chip);overflow:hidden;margin:6px 0}
#bar i{display:block;height:100%;background:var(--accent);width:0}
.row{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:6px}
button{font:inherit;font-size:14px;min-height:40px;padding:6px 12px;border-radius:20px;border:1px solid var(--line);
  background:var(--card);color:var(--ink);cursor:pointer}
button[aria-pressed=true]{background:var(--accent);color:var(--bg);border-color:var(--accent)}
button.small{min-height:36px;font-size:13px;border-radius:8px}
input[type=search],input[type=text],textarea{font:inherit;min-height:42px;padding:8px 10px;border-radius:10px;border:1px solid var(--line);
  background:var(--card);color:var(--ink);flex:1;min-width:150px;width:100%}
textarea{min-height:64px;resize:vertical}
main{padding:10px 12px 90px;max-width:920px;margin:0 auto}
details{border-radius:12px}
details.comp{background:var(--card);border:1px solid var(--line);margin:10px 0}
details.comp>summary{font-size:18px;font-weight:700;padding:14px 12px}
details.proj{border-top:1px solid var(--line);border-radius:0}
details.proj>summary{padding:12px;font-weight:650}
details.sect{border-top:1px dashed var(--line);border-radius:0;background:var(--sub)}
details.sect>summary{padding:10px 12px 10px 20px;font-weight:550;font-size:15px}
details.help{border:1px solid var(--line);background:var(--card);margin:8px 0;font-size:14.5px}
details.help>summary{padding:10px 12px;font-weight:600}
details.help div{padding:0 14px 12px}
summary{list-style:none;cursor:pointer;display:flex;gap:8px;align-items:flex-start}
summary::-webkit-details-marker{display:none}
summary::before{content:"\25B8";color:var(--muted);flex:none;width:1em}
details[open]>summary::before{content:"\25BE"}
summary .n{flex:1;min-width:0}
.meta{display:block;color:var(--muted);font-size:13px;font-weight:400;margin-top:2px}
.score{display:inline-block;font-size:12.5px;font-weight:650;padding:1px 8px;border-radius:10px;background:var(--chip);margin:2px 4px 0 0;white-space:nowrap}
.good{color:var(--good)}.warn{color:var(--warn)}.bad{color:var(--bad)}
.box{margin:0 12px 10px;padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--card);font-size:14px}
.box h4{margin:0 0 4px;font-size:14px}
.box .line{color:var(--muted)}
.clab{padding:8px 12px 2px 20px;font-size:12.5px;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);font-weight:700}
.item{display:flex;gap:10px;padding:10px 12px 10px 20px;border-top:1px dotted var(--line);align-items:flex-start}
.item input[type=checkbox]{flex:none;width:26px;height:26px;margin-top:2px;accent-color:var(--accent)}
.item .t{flex:1;min-width:0}
.item .title{cursor:pointer;overflow-wrap:anywhere}
.item.done .title{text-decoration:line-through;color:var(--muted)}
.pill{display:inline-block;font-size:12px;padding:1px 7px;border-radius:10px;background:var(--chip);margin-right:4px;white-space:nowrap}
.pill.q{background:var(--accent);color:var(--bg)}
.id{color:var(--muted);font-size:12.5px;white-space:nowrap}
.detail{margin:8px 0 2px;font-size:14.5px;overflow-wrap:anywhere}
.detail .d{color:var(--muted);margin:2px 0}
.detail .d b{color:var(--ink);font-weight:600}
.qa{margin:10px 0;padding:10px;border-left:3px solid var(--accent);background:var(--card);border-radius:0 8px 8px 0}
.qa label{display:block;font-weight:600;margin-bottom:6px}
pre.code{white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.45 ui-monospace,Consolas,monospace;background:var(--sub);border:1px solid var(--line);border-radius:8px;padding:10px;margin:6px 0;max-height:70vh;overflow:auto}
.saved{font-size:13px;color:var(--good);margin-left:8px}
#msg{position:fixed;left:50%;bottom:16px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:8px 16px;
  border-radius:20px;font-size:14px;display:none;max-width:90vw;z-index:9}
#intro{color:var(--muted);font-size:14px;margin:4px 0 6px}
.empty{padding:14px;color:var(--muted)}
a{color:var(--accent)}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
@media (prefers-reduced-motion:no-preference){#bar i{transition:width .3s}}
</style>
</head>
<body>
<header>
  <h1>Tickets <a href="/tickets/new/" style="font-size:.9rem;font-weight:400;margin-left:8px">New ticket</a> <a href="/tickets/progress" style="font-size:.9rem;font-weight:400;margin-left:8px">Table view</a> <a href="/tickets/done" style="font-size:.9rem;font-weight:400;margin-left:8px">Done list</a></h1>
  <div id="sum">Loading…</div>
  <div id="bar"><i></i></div>
  <div class="row">
    <label for="q" style="position:absolute;left:-9999px">Search</label>
    <input id="q" type="search" autocomplete="off" placeholder="Search: a word, T-number, or kind">
    <button id="allq" type="button" class="small">All my questions</button>
  </div>
  <pre id="qlist" hidden style="white-space:pre-wrap"></pre>
</header>
<main>
  <details class="help" id="filters"><summary><span class="n">Filters <span id="fsum" class="meta" style="display:inline"></span></span></summary><div>
    <div class="row" role="group" aria-label="Show">
      <button data-f="show" data-v="open" aria-pressed="true">Open</button>
      <button data-f="show" data-v="done" aria-pressed="false">Done</button>
      <button data-f="show" data-v="all" aria-pressed="false">All</button>
    </div>
    <div class="row" role="group" aria-label="Class">
      <button data-f="cls" data-v="necessary" aria-pressed="false">Necessary</button>
      <button data-f="cls" data-v="optional" aria-pressed="false">Optional</button>
      <button data-f="cls" data-v="cosmetic" aria-pressed="false">Cosmetic</button>
      <button data-f="cls" data-v="wish" aria-pressed="false">Wish list</button>
    </div>
    <div class="row" role="group" aria-label="Difficulty">
      <button data-f="level" data-v="easy" aria-pressed="false">Easy</button>
      <button data-f="level" data-v="medium" aria-pressed="false">Medium</button>
      <button data-f="level" data-v="hard" aria-pressed="false">Hard</button>
    </div>
    <div class="row" role="group" aria-label="More">
      <button data-f="rec" data-v="1" aria-pressed="false">Recommended first</button>
      <button data-f="ask" data-v="1" aria-pressed="false">Has a question for me</button>
      <button data-f="min5" data-v="1" aria-pressed="false">5-minute step</button>
      <button data-f="kind" data-v="security" aria-pressed="false">Security</button>
      <button data-f="kind" data-v="broken" aria-pressed="false">Broken</button>
      <button id="fold">Close all sections</button>
    </div>
  </div></details>
  <details class="help"><summary><span class="n">How to read this list</span></summary><div>
    <p><b>Layout:</b> computer, then project, then sections. Each section is about one 2-hour block of work.</p>
    <p><b>Class:</b> Necessary = needed for the project to work and be safe. Optional = worth doing. Cosmetic = looks and wording. Wish list = ideas for later.</p>
    <p><b>Security score</b> (0 to 100, higher is safer): starts at 100 and loses 25 for each open P1 security item, 8 for each P2, 2 for each P3.</p>
    <p><b>Working score</b> (0 to 100, higher is healthier): starts at 100 and loses points for each open necessary item that is not a security item. Broken things cost the most (20 for P1).</p>
    <p><b>Done %</b>: how much of the necessary work is ticked, counted in time. All scores go up as you tick boxes.</p>
    <p><b>5-minute step:</b> items split into small steps show "step 2/5" and what to do now. The 5-minute step filter shows only those; the address ends in ?min=5, so a home-screen shortcut opens straight to it.</p>
    <p><b>Questions:</b> open an item to see questions for you. Type your answer and press Save. It is stored in the list.</p>
    <p><b>Work on it with Claude:</b> press "Copy prompt" on an item, section or project, then paste it into a new Claude session.</p>
  </div></details>
  <div id="intro"></div>
  <div id="list"></div>
  <form id="addf" class="row" style="margin-top:18px">
    <label for="addt" style="position:absolute;left:-9999px">New item</label>
    <input id="addt" type="text" maxlength="300" placeholder="Add an item (goes to All, Inbox)">
    <button type="submit">Add</button>
  </form>
  <p style="color:var(--muted);font-size:13px;margin-top:22px">The list is the file <code>~/nuc-homelab/TODO-ALL.md</code> on the NUC.
  It is in every nightly backup and copied to the SSD and the PC.</p>
</main>
<div id="msg" role="status"></div>
<script>
(function(){
  var data=null,q="",F={show:"open",cls:{},level:{},rec:false,ask:false,min5:false,kind:{}};
  // T0069: the 5-minute filter lives in the URL (?min=5) so a phone shortcut can open straight to it
  try{F.min5=new URLSearchParams(location.search).get("min")==="5"}catch(e){}
  var CLS=["necessary","optional","cosmetic","wish"],CLSN={necessary:"Necessary",optional:"Optional",cosmetic:"Cosmetic",wish:"Wish list"};
  var LV=["easy","medium","hard"];
  var openSet={};try{openSet=JSON.parse(localStorage.getItem("todo-open2")||"{}")}catch(e){}
  function saveOpen(){try{localStorage.setItem("todo-open2",JSON.stringify(openSet))}catch(e){}}
  function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
  // T1017: one grouped list of every open question on the [first] items; "defaults" answers all of them
  document.getElementById("allq").addEventListener("click",function(){
    var pre=document.getElementById("qlist");
    if(!pre.hidden){pre.hidden=true;return}
    fetch("api/questions",{credentials:"same-origin"}).then(function(r){if(!r.ok)throw new Error(r.status);return r.json()})
      .then(function(rows){var n=0,out=[];
        rows.forEach(function(r){out.push(r.id+" "+r.title);r.asks.forEach(function(a){out.push("  "+(++n)+". "+a)})});
        pre.textContent=n?out.join("\n")+"\n\nReply to Claude with 'defaults' to take every recommended choice.":"No open questions.";
        pre.hidden=false})
      .catch(function(e){msg("Could not load the questions ("+e.message+")")})});
  // T0069 step 3: msg(text, undoFn) adds an Undo button and stays 8 s instead of 2.8 s (web-design-guidelines
  // finding 2: a button that changes the file needs a visible undo, not a silent change)
  function msg(t,undo){var m=document.getElementById("msg");m.textContent=t;
    if(undo){var u=el("button","small","Undo");u.type="button";u.style.marginLeft="10px";
      u.addEventListener("click",function(){m.style.display="none";undo()});m.appendChild(u)}
    m.style.display="block";clearTimeout(msg.t);msg.t=setTimeout(function(){m.style.display="none"},undo?8000:2800)}
  function stepDone(it,btn){btn.disabled=true;
    post("api/step",{id:it.id,action:"done"}).then(function(r){var u=r.undo;u.id=it.id;u.action="undo";
      msg(r.step.done?"All "+r.step.n+" steps done: "+it.id:"Step "+(r.step.k-1)+"/"+r.step.n+" done: "+it.id,function(){
        post("api/step",u).then(function(){msg("Undone: "+it.id);load()})
          .catch(function(e){msg("Could not undo ("+e.message+"): the step changed since. Reload.")})});
      load()})
      .catch(function(e){btn.disabled=false;msg("Could not save the step ("+e.message+"). Reload and sign in again.")})}
  function hm(min){if(!min)return"0m";var h=Math.floor(min/60),m=min%60;return (h?h+"h":"")+(m?(h?" ":"")+m+"m":"")}
  function any(o){return Object.keys(o).some(function(k){return o[k]})}
  function unanswered(it){return it.qs.filter(function(x){return !x.a}).length}
  function match(it){
    if(F.show==="open"&&it.done)return false;
    if(F.show==="done"&&!it.done)return false;
    if(any(F.cls)&&!F.cls[it.cls])return false;
    if(any(F.level)&&!F.level[it.level])return false;
    if(any(F.kind)&&!F.kind[it.kind])return false;
    if(F.rec&&!it.rec)return false;
    if(F.ask&&!unanswered(it))return false;
    if(F.min5&&!(it.step&&!it.step.done))return false;
    if(q){var hay=(it.id+" "+it.title+" "+it.kind+" "+it.cls+" "+it.level+" "+it.detail.join(" ")+" "+it.qs.map(function(x){return x.q}).join(" ")).toLowerCase();
      if(!q.split(/\s+/).every(function(w){return hay.indexOf(w)>=0}))return false}
    return true;
  }
  function stats(items){
    var s={total:items.length,open:0,min:0,sec:100,work:100,nTot:0,nDone:0,by:{},lv:{},ask:0};
    CLS.forEach(function(c){s.by[c]=0});LV.forEach(function(l){s.lv[l]=0});
    items.forEach(function(it){
      if(it.cls==="necessary"){s.nTot+=it.min||30;if(it.done)s.nDone+=it.min||30}
      if(it.done)return;
      s.open++;s.min+=it.min;s.by[it.cls]+=it.min;s.lv[it.level]+=it.min;s.ask+=unanswered(it);
      var p=it.pri;
      if(it.kind==="security")s.sec-=(p==="P1"?25:p==="P2"?8:p==="P3"?2:0);
      else if(it.cls==="necessary"){
        if(it.kind==="broken")s.work-=(p==="P1"?20:p==="P2"?6:p==="P3"?2:0);
        else s.work-=(p==="P1"?10:p==="P2"?3:p==="P3"?1:0)}
    });
    s.sec=Math.max(0,s.sec);s.work=Math.max(0,s.work);s.pct=s.nTot?Math.round(100*s.nDone/s.nTot):100;
    return s;
  }
  function band(n){return n>=80?"good":n>=50?"warn":"bad"}
  function word(n){return n>=80?"good":n>=50?"needs work":"poor"}
  function scores(parent,s){
    var a=el("span","score "+band(s.sec),"Security "+s.sec+" ("+word(s.sec)+")");
    var b=el("span","score "+band(s.work),"Working "+s.work+" ("+word(s.work)+")");
    var c=el("span","score",s.pct+"% done");
    parent.appendChild(a);parent.appendChild(b);parent.appendChild(c);
  }
  function avg(list,key){return list.length?Math.round(list.reduce(function(n,s){return n+s[key]},0)/list.length):100}
  function all(node){var out=[];
    if(node.items)return node.items;
    (node.sections||node.projects||node.computers||[]).forEach(function(c){out=out.concat(all(c))});return out}
  function copy(text,what){
    function ok(){msg("Copied the prompt for "+what+". Paste it into a new Claude session.")}
    if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(text).then(ok).catch(function(){window.prompt("Copy this:",text)});
    else window.prompt("Copy this:",text);
  }
  var RULES=" The list is the file ~/nuc-homelab/TODO-ALL.md on the NUC (ssh server@100.64.0.10 over Tailscale; LAN 192.168.1.86 only when Tailscale is down); the page is /todo. First read HANDOFF.md, then read these items in the file (search for the T-numbers), including my Answer and Note lines. Guide me, don't solve it for me unless I am stuck and ask. Never print secrets. When an item is finished and checked, tick it in the file (\"[ ]\" to \"[x]\") and add anything new you find as new items with ~/learning-src/todo_merge.py (fragment format: ~/nuc-homelab/TODO-ALL-format.md).";
  function pItem(c,p,s,it){return "Let's work on to-do item "+it.id+": \""+it.title+"\" (computer: "+c.name+", project: "+p.name+", section: "+s.name+", about "+(it.time||"30m")+", "+it.level+")."+RULES}
  function pSect(c,p,s){var open=s.items.filter(function(i){return !i.done});
    return "Let's work on one 2-hour section of my to-do list: \""+s.name+"\" (computer: "+c.name+", project: "+p.name+"). Open items: "+open.map(function(i){return i.id+" "+i.title}).join("; ")+". Start with the necessary ones, easiest first."+RULES}
  function pProj(c,p){var st=stats(all(p));
    return "Let's plan my work on the project \""+p.name+"\" on "+c.name+" from my to-do list. It has "+st.open+" open items, about "+hm(st.min)+" of work, in these sections: "+p.sections.map(function(s){return s.name}).join("; ")+". Read the whole project in the file, tell me which section to do first and why, then we start it."+RULES}
  function itemRow(c,p,s,it){
    var row=el("div","item"+(it.done?" done":""));
    var cb=el("input");cb.type="checkbox";cb.checked=it.done;cb.setAttribute("aria-label","Done: "+it.title);
    cb.addEventListener("change",function(){toggle(it,cb.checked,cb)});
    var t=el("div","t"),title=el("div","title");title.setAttribute("role","button");title.tabIndex=0;
    if(it.rec)title.appendChild(el("span","pill","★ first"));
    title.appendChild(el("span","pill",it.level));
    if(it.time)title.appendChild(el("span","pill",it.time));
    if(it.kind)title.appendChild(el("span","pill"+(it.kind==="security"||it.kind==="broken"?" bad":""),it.kind));
    var u=unanswered(it);if(u)title.appendChild(el("span","pill q",u+(u>1?" questions":" question")));
    title.appendChild(document.createTextNode(it.title+" "));
    title.appendChild(el("span","id",it.id+" · "+it.pri));
    if(it.step&&!it.step.done){title.insertBefore(el("span","pill","step "+it.step.k+"/"+it.step.n),title.firstChild);
      title.appendChild(el("span","meta","Now: "+it.step.text))}
    var built=false,d=el("div","detail");d.hidden=true;
    function build(){
      built=true;
      it.detail.forEach(function(line){var x=el("div","d"),m=/^(\w[\w ]{0,12}):\s*(.*)$/.exec(line);
        if(m){x.appendChild(el("b",null,m[1]+": "));x.appendChild(document.createTextNode(m[2]))}else x.textContent=line;d.appendChild(x)});
      d.appendChild(codeBox(it));   // T0065: every item, not only those with a Code: line
      it.qs.forEach(function(x,qi){d.appendChild(qa("Question for you: "+x.q,x.a,function(v){x.a=v;return save(it,qi,v)}))});
      d.appendChild(qa("My note (optional)",it.note,function(v){it.note=v;return save(it,-1,v)}));
      var b=el("button","small","Copy next step for Claude");b.type="button";
      b.addEventListener("click",function(){
        fetch("next/"+it.id,{credentials:"same-origin"}).then(function(r){if(!r.ok)throw new Error(r.status);return r.text()})
          .then(function(t){copy(t,it.id)}).catch(function(){copy(pItem(c,p,s,it),it.id)})});
      d.appendChild(b);
    }
    function flip(){if(!built)build();d.hidden=!d.hidden}
    title.addEventListener("click",flip);
    title.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();flip()}});
    t.appendChild(title);
    // T0069 step 3: a real <button> beside the title, not inside it (the title is role=button; nesting two
    // buttons breaks screen readers and the tap would also open the item)
    if(!it.done&&it.step&&!it.step.done){var sb=el("button","small","Done this step");sb.type="button";
      sb.setAttribute("aria-label","Done this step: "+it.step.text);
      sb.addEventListener("click",function(){stepDone(it,sb)});t.appendChild(sb)}
    t.appendChild(d);row.appendChild(cb);row.appendChild(t);
    if(q||F.ask){build();d.hidden=false}
    return row;
  }
  // T0065 (2026-11-21): one "Code" button on EVERY item, labelled with its status (same rule as
  // todo_analysis.status: ticked > suggestion ready (Code: line) > analysed (Review lines) > not started).
  // It shows the analysis page from GET /code/T#### as plain text. "Not started" items also get a Copy prompt
  // button that asks a Claude session for a read-only analysis. The page never edits or runs code.
  function codeStatus(it){
    var has=function(k){return it.detail.some(function(l){return l.indexOf(k+":")===0})};
    return it.done?"verified":has("Code")?"suggestion ready":has("Review")?"analysed":"not started";
  }
  function codeBox(it){
    var id=it.id,st=codeStatus(it),label="Code: "+(st==="not started"?"no analysis yet":st);
    var w=el("div"),b=el("button","small",label),pre=el("pre","code");b.type="button";pre.hidden=true;
    b.addEventListener("click",function(){
      if(!pre.hidden){pre.hidden=true;b.textContent=label;return}
      fetch("code/"+id,{credentials:"same-origin"}).then(function(r){if(!r.ok)throw new Error(r.status);return r.text()})
        .then(function(t){pre.textContent=t;pre.hidden=false;b.textContent="Hide code"})
        .catch(function(e){msg("Could not load the analysis ("+e.message+")")})});
    w.appendChild(b);
    if(st==="not started"){
      var c=el("button","small","Copy prompt");c.type="button";
      c.addEventListener("click",function(){copy("/caveman\nRead-only analysis of "+id+" (change no code). Run on the NUC: "+
        "python3 ~/learning-src/skills_prompt.py doctor "+id+" and run only the skills it names; "+
        "python3 ~/learning-src/todo_analysis.py "+id+" shows what earlier scans found. Then write "+
        "~/nuc-homelab/todo-code/"+id+".md in the todo-code/TEMPLATE.md layout and add a Code: line to the item.",id)});
      w.appendChild(c);
    }
    w.appendChild(pre);return w;
  }
  var qn=0;
  function qa(label,value,saver){
    var w=el("div","qa"),id="qa"+(++qn),l=el("label",null,label);l.htmlFor=id;
    var ta=el("textarea");ta.id=id;ta.value=value||"";ta.maxLength=1500;
    var b=el("button","small","Save");b.type="button";var ok=el("span","saved");
    b.addEventListener("click",function(){ok.textContent="";saver(ta.value.trim()).then(function(){ok.textContent="Saved in the list"})
      .catch(function(e){ok.textContent="";msg("Could not save ("+e.message+"). Reload and sign in again.")})});
    w.appendChild(l);w.appendChild(ta);var r=el("div","row");r.appendChild(b);r.appendChild(ok);w.appendChild(r);return w;
  }
  function det(cls,key,forceOpen){
    var d=el("details",cls);d.open=forceOpen||!!openSet[key];
    d.addEventListener("toggle",function(){if(!forceOpen){openSet[key]=d.open;saveOpen()}});return d;
  }
  function render(){
    var list=document.getElementById("list");list.textContent="";qn=0;
    var everything=all(data),S=stats(everything),force=!!q||F.ask||F.rec||F.min5;
    var projStats=[];data.computers.forEach(function(c){c.projects.forEach(function(p){projStats.push(stats(all(p)))})});
    document.getElementById("sum").textContent=S.open+" open, "+(S.total-S.open)+" done · about "+Math.round(S.min/60)+" hours left ("+
      Math.round(S.by.necessary/60)+"h necessary) · security "+avg(projStats,"sec")+", working "+avg(projStats,"work")+
      (S.ask?" · "+S.ask+" questions for you":"")+(data.updated?" · changed "+data.updated:"");
    document.querySelector("#bar i").style.width=S.pct+"%";
    document.getElementById("intro").textContent=(data.intro||[]).join(" ");
    var nf=(F.show!=="open"?1:0)+Object.keys(F.cls).filter(function(k){return F.cls[k]}).length+Object.keys(F.level).filter(function(k){return F.level[k]}).length+
      Object.keys(F.kind).filter(function(k){return F.kind[k]}).length+(F.rec?1:0)+(F.ask?1:0)+(F.min5?1:0);
    document.getElementById("fsum").textContent=nf?"("+nf+" on)":"";
    var shown=0;
    data.computers.forEach(function(c){
      var cItems=all(c),cShown=cItems.filter(match);if(!cShown.length)return;
      var cs=stats(cItems),ps=c.projects.map(function(p){return stats(all(p))});
      var cd=det("comp","c:"+c.name,force),sm=el("summary"),n=el("span","n",c.name);
      var meta=el("span","meta",cs.open+" open · "+hm(cs.min)+" left ("+hm(cs.by.necessary)+" necessary) · "+c.projects.length+" projects");
      n.appendChild(meta);var sc=el("span","meta");scores(sc,{sec:avg(ps,"sec"),work:avg(ps,"work"),pct:cs.pct});n.appendChild(sc);
      sm.appendChild(n);cd.appendChild(sm);
      c.projects.forEach(function(p){
        var pItems=all(p),pShown=pItems.filter(match);if(!pShown.length)return;
        var st=stats(pItems),pd=det("proj","p:"+c.name+"/"+p.name,force),ps2=el("summary"),pn=el("span","n",p.name);
        pn.appendChild(el("span","meta",st.open+" open · "+hm(st.min)+" left · "+p.sections.length+" sections"+(st.ask?" · "+st.ask+" questions":"")));
        var sc2=el("span","meta");scores(sc2,st);pn.appendChild(sc2);ps2.appendChild(pn);pd.appendChild(ps2);
        var built=false;
        function build(){
          if(built)return;built=true;
          var box=el("div","box");box.appendChild(el("h4",null,"Time left in this project: "+hm(st.min)));
          box.appendChild(el("div","line","By class: "+CLS.map(function(k){return CLSN[k]+" "+hm(st.by[k])}).join(" · ")));
          box.appendChild(el("div","line","By difficulty: "+LV.map(function(k){return k+" "+hm(st.lv[k])}).join(" · ")));
          var b=el("button","small","Copy prompt: plan this project with Claude");b.type="button";b.style.marginTop="8px";
          b.addEventListener("click",function(){copy(pProj(c,p),p.name)});box.appendChild(b);pd.appendChild(box);
          var recs=[];p.sections.forEach(function(s){s.items.forEach(function(it){if(it.rec&&!it.done&&match(it))recs.push([s,it])})});
          if(recs.length&&!F.rec){
            recs.sort(function(a,b){return LV.indexOf(a[1].level)-LV.indexOf(b[1].level)});
            var rd=det("sect","r:"+c.name+"/"+p.name,force),rs=el("summary"),rn=el("span","n","★ Recommended first");
            rn.appendChild(el("span","meta",recs.length+" items · "+hm(recs.reduce(function(n,x){return n+x[1].min},0))+" · easiest first"));
            rs.appendChild(rn);rd.appendChild(rs);recs.forEach(function(x){rd.appendChild(itemRow(c,p,x[0],x[1]))});pd.appendChild(rd);
          }
          p.sections.forEach(function(s){
            var items=s.items.filter(match);if(!items.length)return;
            var ss=stats(s.items),sd=det("sect","s:"+c.name+"/"+p.name+"/"+s.name,force),s3=el("summary"),sn=el("span","n",s.name);
            sn.appendChild(el("span","meta",ss.open+" open · "+hm(ss.min)+(ss.min>150?" (more than one 2-hour block)":"")+(ss.ask?" · "+ss.ask+" questions":"")));
            s3.appendChild(sn);sd.appendChild(s3);
            var sb=false;
            function sbuild(){
              if(sb)return;sb=true;
              var b2=el("button","small","Copy prompt: do this section with Claude");b2.type="button";b2.style.margin="4px 12px 6px 20px";
              b2.addEventListener("click",function(){copy(pSect(c,p,s),"this section")});sd.appendChild(b2);
              items.sort(function(a,b){return (CLS.indexOf(a.cls)-CLS.indexOf(b.cls))||(LV.indexOf(a.level)-LV.indexOf(b.level))});
              var last="";items.forEach(function(it){
                if(it.cls!==last){last=it.cls;var m=items.filter(function(i){return i.cls===last&&!i.done}).reduce(function(n,i){return n+i.min},0);
                  sd.appendChild(el("div","clab",CLSN[last]+" · "+hm(m)))}
                sd.appendChild(itemRow(c,p,s,it))});
            }
            if(sd.open)sbuild();sd.addEventListener("toggle",function(){if(sd.open)sbuild()});
            pd.appendChild(sd);
          });
        }
        if(pd.open)build();pd.addEventListener("toggle",function(){if(pd.open)build()});
        shown+=pShown.length;cd.appendChild(pd);
      });
      list.appendChild(cd);
    });
    if(!shown)list.appendChild(el("div","empty","Nothing matches. Open Filters and choose All, or clear the search."));
  }
  function post(path,body){return fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body),credentials:"same-origin"})
    .then(function(r){if(!r.ok)throw new Error(r.status);return r.json()})}
  function toggle(it,done,cb){
    post("api/toggle",{id:it.id,done:done}).then(function(){it.done=done;msg(done?"Done: "+it.id:"Reopened: "+it.id);render()})
      .catch(function(e){cb.checked=!done;msg("Could not save ("+e.message+"). Reload and sign in again.")});
  }
  function save(it,qi,text){return post("api/answer",{id:it.id,q:qi,text:text})}
  function load(){fetch("api/list",{credentials:"same-origin"}).then(function(r){if(!r.ok)throw new Error(r.status);return r.json()})
    .then(function(d){data=d;render()}).catch(function(e){document.getElementById("sum").textContent="Could not load the list ("+e.message+"). Reload the page."})}
  document.querySelectorAll("button[data-f]").forEach(function(b){b.addEventListener("click",function(){
    var f=b.getAttribute("data-f"),v=b.getAttribute("data-v");
    if(f==="show"){F.show=v;document.querySelectorAll("button[data-f=show]").forEach(function(x){x.setAttribute("aria-pressed",x===b)})}
    else if(f==="rec"||f==="ask"||f==="min5"){F[f]=!F[f];b.setAttribute("aria-pressed",F[f]);
      if(f==="min5")try{history.replaceState(null,"",F.min5?"?min=5":location.pathname)}catch(e){}}
    else{F[f][v]=!F[f][v];b.setAttribute("aria-pressed",!!F[f][v])}
    render()})});
  var qt;document.getElementById("q").addEventListener("input",function(e){clearTimeout(qt);qt=setTimeout(function(){q=e.target.value.trim().toLowerCase();render()},250)});
  document.getElementById("fold").addEventListener("click",function(){openSet={};saveOpen();render()});
  document.getElementById("addf").addEventListener("submit",function(e){e.preventDefault();var i=document.getElementById("addt");
    if(!i.value.trim())return;post("api/add",{title:i.value}).then(function(r){i.value="";msg("Added "+r.id+" under All, Inbox");load()})
      .catch(function(er){msg("Could not add ("+er.message+")")})});
  if(F.min5){var m5=document.querySelector("button[data-f=min5]");if(m5)m5.setAttribute("aria-pressed","true");document.getElementById("filters").open=true}
  load();
})();
</script>
</body>
</html>
"""


class H(BaseHTTPRequestHandler):
    server_version = "todo"

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (datetime.now(TZ).strftime("%F %T"), fmt % args))

    def send(self, code, body, ctype="application/json", csp=None):
        raw = body if isinstance(body, bytes) else body.encode("utf-8")
        # 2026-12-06 (ticket v2): /api/progress is ~0.7 MB of JSON; gzip it when the browser accepts it (~8x smaller)
        gz = len(raw) > 4096 and "gzip" in (self.headers.get("Accept-Encoding") or "")
        if gz:
            raw = gzip.compress(raw, 5)
        self.send_response(code)
        if gz:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", csp or "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def allowed(self):
        if (self.headers.get("X-Auth-Email") or "").strip().lower() == ADMIN:
            return True
        self.send(403, '{"error":"not available"}')
        return False

    def redirect(self, code, loc):
        """12-08: a plain redirect (LIVE switch); loc is ours, never user input beyond a digits-only number."""
        self.send_response(code)
        self.send_header("Location", loc)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def do_GET(self):
        if not self.allowed():
            return
        path, to, old = live_route(self.path.split("?")[0])
        if to:
            return self.redirect(302 if "/#t/" in to else 308, to)
        if path in ("/", "/index.html", "/list", "/list/") and progress_page:
            # 2026-12-07 (Jason: "This becomes the new /tickets, swap them, I don't like the original"): /tickets/
            # opens the Nova purple table (progress_page). WAS the original list below, now at /tickets/list.
            self.send(*progress_page.handle_get("/progress"), csp=progress_page.CSP)
        elif path in ("/", "/index.html", "/list", "/list/"):
            # the original list (also the fallback if progress_page failed to import)
            self.send(200, PAGE, "text/html")
        elif path == "/api/list":
            self.send(200, json.dumps(read_list()))
        elif re.fullmatch(r"/next/P[0-3]-[A-Z]+-[a-z0-9-]+", path):
            # T1017: the autopilot's next-step prompt for one item (todo_next.py), plain text, read-only
            self.send(*next_prompt(path[6:]))
        elif path == "/api/questions":
            # T1017: every unanswered Ask line of the [first] items, one grouped list
            self.send(*questions_json())
        elif re.fullmatch(r"/code/P[0-3]-[A-Z]+-[a-z0-9-]+", path):
            # T0065 (2026-11-21): the item's analysis page, built from scans ALREADY done by todo_analysis.build()
            # (findings, scan results, plan, suggested code; "none yet" marks a gap), then the full todo-code file
            # when there is one. BEFORE: only the ~100 items with a Code: line had a button, showing the raw file.
            # Plain text, shown with textContent on the page: never run, never parsed as HTML.
            self.send(*code_page(path[6:]))
        elif tickets_app and (bp := tickets_app.handle_get(path)):
            # 2026-12-07: the beta ticket app preview (real rows, fake writes), see tickets_app.py. Called ONCE
            # (round 4: WAS check-then-call, which would build a ticket PDF twice).
            self.send(*bp, csp=tickets_app.CSP)
        elif progress_page and progress_page.handle_get(path):
            # P2-OPS-ticket-system-v2-parts-1-n part 4: 1-of-n progress bars by address tree, see progress_page.py
            self.send(*progress_page.handle_get(path), csp=progress_page.CSP)   # strict: no inline script
        elif case_page and case_page.handle_get(path):
            # P2-OPS-ticket-system-v2-parts-1-n part 4b: one ticket as a case view, see case_page.py (read-only)
            self.send(*case_page.handle_get(path), csp=case_page.CSP)   # strict: no inline script
        elif work_stats and work_stats.handle_get(path):
            # P2-OPS-ticket-system-v2-parts-1-n part 4c: work counters by domain > page, see work_stats.py (read-only)
            self.send(*work_stats.handle_get(path), csp=work_stats.CSP)   # strict: no inline script
        elif done_page and done_page.handle_get(path, TZ):
            # T1068 (2026-11-28): /done (the running tally of finished work) and /api/done, see done_page.py
            self.send(*done_page.handle_get(path, TZ))
        else:
            self.send(404, '{"error":"not found"}')

    def do_POST(self):
        if not self.allowed():
            return
        path0 = self.path.split("?")[0]
        if case_page and re.fullmatch(r"/api/case/\d{1,6}/pic", path0):
            # P2-OPS-ticket-system-v2-parts-1-n 4b (2026-12-06): picture upload, raw image body, so it cannot pass the
            # JSON-only rule below. Same CSRF idea instead: same-origin only, and an image/* Content-Type, which a
            # cross-site page can only send with fetch() after a CORS preflight this server never answers.
            if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none") or \
                    not (self.headers.get("Content-Type") or "").startswith("image/"):
                return self.send(403, '{"error":"cross-site or not an image"}')
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return self.send(400, '{"error":"bad length"}')
            return self.send(*case_page.handle_upload(path0, n, self.rfile))
        # a browser form from another site cannot send JSON without a preflight; refuse anything cross-site anyway
        if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none") or \
                "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.send(403, '{"error":"cross-site"}')
        try:
            n = int(self.headers.get("Content-Length") or 0)
            # T0963 (2026-11-21): an empty body is a bad request (400), not "too big" (413 was answered for both)
            if n <= 0:
                return self.send(400, '{"error":"empty body"}')
            if n > MAX_BODY:
                return self.send(413, '{"error":"too big"}')
            body = json.loads(self.rfile.read(n).decode("utf-8"))
            if not isinstance(body, dict):
                raise ValueError
        except (ValueError, UnicodeDecodeError):
            return self.send(400, '{"error":"bad request"}')
        path, to, old = live_route(self.path.split("?")[0], "POST")
        if to:
            return self.send(404, '{"error":"not found"}')   # a POST is never redirected
        if path == "/api/toggle":
            # T0963: "done" must be a real true/false. bool("false") is True, so a string used to TICK the item.
            if not isinstance(body.get("done"), bool):
                return self.send(400, '{"error":"done must be true or false"}')
            ok = toggle(str(body.get("id", "")), body["done"])
            self.send(200 if ok else 404, json.dumps({"ok": ok}))
        elif path == "/api/answer":
            try:
                qi = int(body.get("q", 0))
            except (TypeError, ValueError):
                return self.send(400, '{"error":"bad request"}')
            ok = answer(str(body.get("id", "")), qi, str(body.get("text", "")))
            self.send(200 if ok else 404, json.dumps({"ok": ok}))
        elif path == "/api/step":
            # T0069 step 3: "Done this step" button + Undo (step_action)
            code, out = step_action(str(body.get("id", "")), body)
            self.send(code, json.dumps(out))
        elif case_page and path.startswith("/api/case/"):
            # 4b: technician note + picture remove, owner-only (allowed() above), see case_page.handle_post
            self.send(*(case_page.handle_post(path, body) or (404, '{"error":"not found"}')))
        elif tickets_app and path.startswith("/beta/api/") and (bp := tickets_app.handle_post(path, body)):
            # 12-08 beta part 4/8: answer / note / new ticket from /tickets/beta/ (owner + same-origin + JSON checked above)
            self.send(*bp)
        elif path == "/api/add":
            new_id = add(str(body.get("title", "")))
            self.send(200 if new_id else 400, json.dumps({"id": new_id}))
        else:
            self.send(404, '{"error":"not found"}')


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
