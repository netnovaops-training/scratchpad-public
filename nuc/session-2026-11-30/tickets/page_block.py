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

