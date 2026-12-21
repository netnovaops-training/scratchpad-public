#!/usr/bin/env python3
"""tickets_v2.py - ticket system v2 add-ons: parts 1..n, skills per part, address tree, badges, dupes, SQLite.

Ticket: P2-OPS-ticket-system-v2-parts-1-n (Jason 2026-12-06: "if the chat session breaks I know I was on x of n",
"each part has the skills it needs", "Before / Mid / After", "tree by domain > subdomain > page", "security shield
red..blue, green when done", "priority bolt", "look for duplicates", "make it a DB if it sorts faster").

Kept out of tickets_lib.py on purpose (that file is ~400 lines; repo-hygiene keeping-files-small). Same rules as the
lib: one lock, temp file + rename, line edits only, the index is rebuilt after every change.

What a ticket file gains (all optional, so the 1000 old tickets stay valid):
  - **Address:** example.com > abyss > /new        the tree path, " > " between levels
  ## Parts                                              one line per 15-30 min piece, before ## History:
  - [ ] 1/3 Before (15m): Design the fix · skills: /backend-design:design
  Part marks are Jason's five states: [ ] not started, [~] started (not finished), [x] finished, [-] skipped,
  [!] error. Evidence for a part goes into History ("Part 2/3 finished: ..."), so the part line stays short.

Badges are computed, never stored (so they cannot go stale):
  security shield: closed -> green; SEC P0/P1 red, SEC P2 orange, SEC P3 yellow, any other category blue.
  priority bolt:   P0 red, P1 orange, P2 yellow, P3 blue.
OUTCOME: tests in test_tickets_v2.py (temp repo, never the live one); results in the session README.
"""
import re
import sqlite3

import tickets_lib as tl

PHASES = ("Before", "Mid", "After")
MARKS = {" ": "not started", "~": "started", "x": "finished", "-": "skipped", "!": "error"}
PART_RE = re.compile(r"^- \[([ ~x!-])\] (\d+)/(\d+) (Before|Mid|After) \(([^)]*)\): (.*?)(?: · skills: (.*))?$")
SEC_BADGE = {"closed": "🟢", "red": "🔴", "orange": "🟠", "yellow": "🟡", "blue": "🔵"}
PRI_BADGE = {"P0": "⚡🔴", "P1": "⚡🟠", "P2": "⚡🟡", "P3": "⚡🔵"}

# Skills per phase, in code-life-cycle order. Category-specific ones are added in default_skills().
SKILLS = {
    "Before": ["/backend-design:design"],
    "Mid": ["/repo-hygiene:testing-new-code"],
    "After": ["/backend-design:audit", "/security-review", "/code-review"],
}


def default_skills(phase, cat):
    """The slash skills a part of this phase needs for a ticket of this category (Jason 12-06 list)."""
    s = list(SKILLS[phase])
    if cat == "UI" and phase == "Before":
        s = ["/frontend-design:frontend-design", "/ui-ux-pro-max:design"]
    if cat == "UI" and phase == "After":
        s.append("/better-accessibility")
    if cat == "DB" and phase == "After":
        s.insert(0, "/backend-design:review-migration")
    return s


# --- badges -----------------------------------------------------------------------------------------------------

def sec_level(t):
    """'closed' | 'red' | 'orange' | 'yellow' | 'blue' for one parsed ticket."""
    if t["closed"]:
        return "closed"
    pri, cat = t["name"][:2], t["name"].split("-")[1]
    if cat != "SEC":
        return "blue"
    return {"P0": "red", "P1": "red", "P2": "orange"}.get(pri, "yellow")


def badges(t):
    """Shield + bolt string for lists, e.g. '🔴⚡🟠'."""
    return SEC_BADGE[sec_level(t)] + PRI_BADGE[t["name"][:2]]


# --- parts ------------------------------------------------------------------------------------------------------

def parts(t):
    """Parsed part lines of a ticket: [{mark, n, of, phase, effort, text, skills[]}]."""
    out = []
    for line in t["text"].splitlines():
        m = PART_RE.match(line)
        if m:
            out.append({"mark": m.group(1), "n": int(m.group(2)), "of": int(m.group(3)), "phase": m.group(4),
                        "effort": m.group(5), "text": m.group(6),
                        "skills": (m.group(7) or "").split()})
    return out


def _part_line(p, total):
    sk = f" · skills: {' '.join(p['skills'])}" if p["skills"] else ""
    return f"- [{p['mark']}] {p['n']}/{total} {p['phase']} ({p['effort']}): {p['text']}{sk}"


def _write_parts(text, plist):
    """Replace (or insert before ## History) the ## Parts section; renumbers n/total in phase order."""
    order = {ph: i for i, ph in enumerate(PHASES)}
    plist = sorted(plist, key=lambda p: (order[p["phase"]], p["n"]))
    for i, p in enumerate(plist, 1):
        p["n"] = i
    block = ["## Parts", ""] + [_part_line(p, len(plist)) for p in plist] + [""]
    lines = text.split("\n")
    if "## Parts" in lines:
        s = lines.index("## Parts")
        e = s + 1
        while e < len(lines) and not lines[e].startswith("## "):
            e += 1
        lines[s:e] = block
    else:
        h = lines.index("## History") if "## History" in lines else len(lines)
        lines[h:h] = block
    return "\n".join(lines)


def part_add(name, text, phase="Mid", effort="15m", skills=None):
    """Add one part; skills default to the phase's life-cycle skills. Returns the new part count."""
    if phase not in PHASES:
        raise tl.TicketError(f"phase one of {', '.join(PHASES)}")
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        raise tl.TicketError("part text is empty")
    with tl.locked():
        t = tl.read(name)
        plist = parts(t)
        sk = skills if skills is not None else default_skills(phase, name.split("-")[1])
        plist.append({"mark": " ", "n": 10_000, "of": 0, "phase": phase, "effort": effort, "text": text,
                      "skills": sk})
        tl.write(t["path"], _write_parts(t["text"], plist))
        tl.build_index()
    return len(plist)


def scaffold(name):
    """Give a ticket with no parts the standard Before / Mid / After three, with their skills."""
    t = tl.read(name)
    if parts(t):
        raise tl.TicketError(f"{name} has parts already")
    plan = t["fields"].get("Plan", "") or "the fix"
    part_add(name, "Scope: read the ticket, the affected files and their parent/child pages; write the plan",
             "Before", "15m")
    part_add(name, f"Build and test: {plan[:120]}", "Mid", "30m")
    part_add(name, "Final audit, then commit and PR", "After", "15m")


def part_mark(name, n, mark, evidence=""):
    """Set part n to one of the five marks; a History line records it (with evidence when given)."""
    rev = {v: k for k, v in MARKS.items()}
    mark = rev.get(mark, mark)
    if mark not in MARKS:
        raise tl.TicketError(f"mark one of: {', '.join(MARKS.values())}")
    if mark in "x!-" and not (evidence or "").strip():
        raise tl.TicketError("finished, skipped or error needs a short reason or evidence")
    with tl.locked():
        t = tl.read(name)
        plist = parts(t)
        hit = [p for p in plist if p["n"] == n]
        if not hit:
            raise tl.TicketError(f"{name} has no part {n}")
        hit[0]["mark"] = mark
        text = _write_parts(t["text"], plist)
        ev = re.sub(r"\s+", " ", evidence or "").strip()
        text = tl._add_history(text, f"Part: ({tl.today()}) {n}/{len(plist)} {MARKS[mark]}" + (f": {ev}" if ev else ""))
        tl.write(t["path"], text)
        tl.build_index()


def where(t):
    """'part 2/5 Mid (started): text' for the first part not finished/skipped, or a short state."""
    plist = parts(t)
    if not plist:
        return "no parts yet"
    for p in plist:
        if p["mark"] in " ~!":
            return f"part {p['n']}/{len(plist)} {p['phase']} ({MARKS[p['mark']]}): {p['text']}"
    return f"all {len(plist)} parts done"


# --- address tree -----------------------------------------------------------------------------------------------

def address(t):
    """The ticket's Address field split into levels, or [] when not set."""
    a = t["fields"].get("Address", "").strip()
    return [x.strip() for x in a.split(">") if x.strip()] if a else []


def set_address(name, path):
    """Set (or add, right after Title) the Address field. path like 'example.com > abyss > /new'."""
    levels = [x.strip() for x in (path or "").split(">") if x.strip()]
    if not levels:
        raise tl.TicketError("empty address")
    val = " > ".join(levels)
    with tl.locked():
        t = tl.read(name)
        if "Address" in t["fields"]:
            text = tl._set_field(t["text"], "Address", val)
        else:
            text = re.sub(r"^(- \*\*Title:\*\*.*)$", lambda m: m.group(1) + f"\n- **Address:** {val}",
                          t["text"], count=1, flags=re.M)
        tl.write(t["path"], text)
        tl.build_index()


RANK = {"In Progress": 1, "Next": 2, "Open": 3, "Blocked": 4}


def rank(t):
    """1 = being worked now, 2 = next, 3 = open, 4 = blocked; P0 before P3 inside each."""
    return (RANK.get(t["fields"].get("Status", "Open"), 3), t["name"][:2], t["name"])


def tree(tickets):
    """Nested dict {level: {"_t": [tickets], child: {...}}}; tickets without an Address go under '(no address)'."""
    root = {"_t": []}
    for t in tickets:
        node = root
        for lvl in address(t) or ["(no address)"]:
            node = node.setdefault(lvl, {"_t": []})
        node["_t"].append(t)
    return root


def _count(node):
    return len(node["_t"]) + sum(_count(v) for k, v in node.items() if k != "_t")


def render_tree(node, depth=0):
    """Text lines: each level with its open count, then its tickets in rank order with badges and current part."""
    out = []
    for k in sorted(x for x in node if x != "_t"):
        out.append(f"{'  ' * depth}{k} ({_count(node[k])})")
        out += render_tree(node[k], depth + 1)
    for t in sorted(node["_t"], key=rank):
        r = rank(t)[0]
        out.append(f"{'  ' * depth}- #{r} {badges(t)} {t['name']}  {t['fields'].get('Title', '')[:70]}  [{where(t)}]")
    return out


# --- duplicates -------------------------------------------------------------------------------------------------

STOP = set("a an the and or of to for in on at by with from is are be it its this that as into not no new "
           "jason nuc pc pi all every one does never still now".split())


def _words(t):
    """Title words without stop words, crudely stemmed (works -> work) so near-same titles match."""
    ws = re.findall(r"[a-z0-9]+", t["fields"].get("Title", "").lower())
    return {w[:-1] if w.endswith("s") and len(w) > 4 else w for w in ws if w not in STOP and len(w) > 2}


def dupes(tickets, threshold=0.5):
    """Pairs of open tickets whose title words overlap (Jaccard >= threshold), best first."""
    ws = [(t, _words(t)) for t in tickets]
    out = []
    for i, (a, wa) in enumerate(ws):
        for b, wb in ws[i + 1:]:
            if wa and wb:
                j = len(wa & wb) / len(wa | wb)
                if j >= threshold:
                    out.append((round(j, 2), a["name"], b["name"]))
    return sorted(out, reverse=True)


# --- SQLite copy ------------------------------------------------------------------------------------------------

def to_sqlite(path):
    """Write a throwaway SQLite copy for fast sorting/filtering. The ticket files stay the truth."""
    rows = []
    for t in tl.all_tickets(closed=True):
        f, plist = t["fields"], parts(t)
        rows.append((t["name"], t["name"][:2], t["name"].split("-")[1], f.get("Status", ""), f.get("Title", ""),
                     f.get("Address", ""), f.get("Target Device / Env", "").split(" (")[0],
                     f.get("Effort / Need / Difficulty", "").split(" / ")[0], sec_level(t),
                     sum(p["mark"] in "x-" for p in plist), len(plist), int(t["closed"])))
    db = sqlite3.connect(path)
    db.executescript("DROP TABLE IF EXISTS tickets; CREATE TABLE tickets (name TEXT PRIMARY KEY, pri TEXT, cat TEXT,"
                     " status TEXT, title TEXT, address TEXT, env TEXT, effort TEXT, security TEXT,"
                     " parts_done INT, parts_total INT, closed INT);")
    db.executemany("INSERT INTO tickets VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    db.commit()
    db.close()
    return len(rows)


# --- # tags, progress, follow-ups (Jason 2026-12-06, second message) ---------------------------------------------
# "we are using # for key words so they become uniform and sortable, make a standard 15 list ... #done, #open,
#  pending if working and #unfinished if the ticket has not been finished in 2 days ... start a timer for 2 days
#  ... write a follow up about which ticket, what part, what's missing and how long eta".

KIND_TAGS = ("#security", "#design", "#connectivity", "#configuration", "#backup", "#database", "#api",
             "#interface", "#docs", "#monitoring", "#automation", "#hardware", "#accounts", "#ai", "#cleanup")
STATE_TAGS = ("#open", "#pending", "#unfinished", "#blocked", "#done")
CAT_TAG = {"SEC": "#security", "DB": "#database", "API": "#api", "OPS": "#configuration", "UI": "#interface",
           "NET": "#connectivity", "BAK": "#backup", "DOC": "#docs"}
# keyword -> extra kind tag; checked against name + title + Address (first match per tag)
TAG_RULES = [
    ("#design", r"design|redesign|layout|theme|font|style|logo|colou?r"),
    ("#connectivity", r"caddy|tunnel|dns|tailscale|network|wifi|vpn|port\b|lan\b|cloudflare|ssh"),
    ("#configuration", r"config|compose|docker|container|cron|setting|systemd|\.env\b|caddyfile"),
    ("#backup", r"backup|kopia|restore|snapshot|rclone|copy|vault"),
    ("#database", r"database|sqlite|mariadb|postgres|\bdb\b|migration|dump"),
    ("#monitoring", r"monitor|alert|uptime|kuma|watch|health|log\b|logs\b|grafana|ntfy|email"),
    ("#automation", r"autopilot|automat|schedule|nightly|routine|cron|script|n8n|hermes"),
    ("#hardware", r"\bssd\b|drive|disk|fan|nvme|\bpi 4\b|\bpi 5\b|card|usb|hardware|printer"),
    ("#accounts", r"password|passkey|token|key\b|keys\b|secret|oidc|sign[- ]?in|login|account|proton"),
    ("#ai", r"\bai\b|llm|ollama|gateway|claude|gemini|openai|mcp|model"),
    ("#cleanup", r"clean|remove|retire|delete|tidy|old\b|stale|leftover|unused"),
]


def kind_tags(t):
    """Stored Tags field if set, else category tag + keyword tags (at most 4, category first)."""
    stored = t["fields"].get("Tags", "").split()
    if stored:
        return [x for x in stored if x in KIND_TAGS]
    hay = f"{t['name']} {t['fields'].get('Title', '')} {t['fields'].get('Address', '')}".lower()
    tags = [CAT_TAG[t["name"].split("-")[1]]]
    for tag, rx in TAG_RULES:
        if tag not in tags and re.search(rx, hay):
            tags.append(tag)
    return tags[:4]


def set_tags(name, tags):
    """Store the kind tags (only the standard 15 are kept), added after Address/Title like set_address."""
    tags = [x if x.startswith("#") else "#" + x for x in tags]
    bad = [x for x in tags if x not in KIND_TAGS]
    if bad:
        raise tl.TicketError(f"not a standard tag: {' '.join(bad)} (use {' '.join(KIND_TAGS)})")
    val = " ".join(dict.fromkeys(tags))
    with tl.locked():
        t = tl.read(name)
        if "Tags" in t["fields"]:
            text = tl._set_field(t["text"], "Tags", val)
        else:
            anchor = "Address" if "Address" in t["fields"] else "Title"
            text = re.sub(rf"^(- \*\*{anchor}:\*\*.*)$", lambda m: m.group(1) + f"\n- **Tags:** {val}",
                          t["text"], count=1, flags=re.M)
        tl.write(t["path"], text)
        tl.build_index()


_DATE = re.compile(r"\((\d{4}-\d{2}-\d{2})")


def started_on(t):
    """Date work started: the first History line that set In Progress or marked a part started; else None."""
    for h in t["history"]:
        if (h.startswith("Status:") and "In Progress" in h) or (h.startswith("Part:") and " started" in h):
            m = _DATE.search(h)
            if m:
                return m.group(1)
    return None


def is_pending(t):
    return not t["closed"] and (t["fields"].get("Status") == "In Progress" or
                                any(p["mark"] in "~x" for p in parts(t)))


def state_tag(t, today=None):
    """#done / #blocked / #unfinished (pending and started 2+ days ago) / #pending / #open."""
    import datetime as dt
    if t["closed"]:
        return "#done"
    if t["fields"].get("Status") == "Blocked":
        return "#blocked"
    if is_pending(t):
        s = started_on(t)
        today = today or tl.today()
        if s and (dt.date.fromisoformat(today) - dt.date.fromisoformat(s)).days >= 2:
            return "#unfinished"
        return "#pending"
    return "#open"


def tags(t, today=None):
    return [state_tag(t, today)] + kind_tags(t)


def progress(t):
    """{done, total, pct, color}: finished+skipped parts over all parts; closed = 100; no parts = 0 of 1."""
    plist = parts(t)
    total = len(plist) or 1
    done = total if t["closed"] else sum(p["mark"] in "x-" for p in plist)
    pct = round(100 * done / total)
    color = "green" if pct >= 100 else "yellow" if pct >= 50 else "red"
    return {"done": done, "total": total, "pct": pct, "color": color}


def text_bar(t, width=12):
    """Terminal bar: filled blocks in red/yellow/green by percent, '|' tick between parts."""
    pr = progress(t)
    ansi = {"red": "31", "yellow": "33", "green": "32"}[pr["color"]]
    cells = []
    for i in range(pr["total"]):
        cells.append("█" * max(1, width // pr["total"]) if i < pr["done"] else "░" * max(1, width // pr["total"]))
    return f"\033[{ansi}m{'|'.join(cells)}\033[0m {pr['done']}/{pr['total']} {pr['pct']}%"


EFFORT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*([mh])")


def minutes(effort):
    m = EFFORT_RE.search(effort or "")
    return 0 if not m else int(float(m.group(1)) * (60 if m.group(2) == "h" else 1))


def followup_text(t):
    """Which ticket, what part, what's missing, ETA (sum of the efforts of the parts left)."""
    plist = parts(t)
    left = [p for p in plist if p["mark"] not in "x-"]
    if plist:
        eta = sum(minutes(p["effort"]) for p in left)
        miss = "; ".join(f"{p['n']}/{len(plist)} {p['text'][:60]}" for p in left[:3]) or "nothing"
    else:
        eta = minutes(t["fields"].get("Effort / Need / Difficulty", ""))
        miss = "no parts written yet: split it with `tickets.py parts NAME --scaffold`"
    eta_s = f"{eta // 60}h{eta % 60:02d}m" if eta >= 60 else f"{eta}m"
    return (f"Follow-up #unfinished: started {started_on(t) or '?'}, now at {where(t)}. Missing: {miss}. "
            f"ETA about {eta_s} of work.")


def followups(write=False, today=None):
    """Tickets that are #unfinished and have had no follow-up in the last 2 days; writes a History line if asked."""
    import datetime as dt
    today = today or tl.today()
    out = []
    for t in tl.all_tickets():
        if state_tag(t, today) != "#unfinished":
            continue
        last = [_DATE.search(h).group(1) for h in t["history"] if h.startswith("Review:") and
                "Follow-up #unfinished" in h and _DATE.search(h)]
        if last and (dt.date.fromisoformat(today) - dt.date.fromisoformat(last[-1])).days < 2:
            continue
        msg = followup_text(t)
        out.append((t["name"], msg))
        if write:
            tl.note(t["name"], msg)
    return out


# --- tech, app, machine and severity tags (Jason 2026-12-06, third message) ----------------------------------------
# "add what two main code or tech is involved with #rust #java #hermes; you don't have to make up one ... programming
#  language #program or app like hermes and severity; if it has no domain ... the machine instead, add #machines".
# Only evidence in the ticket's own text counts (file extensions, tool names); no evidence -> no tag.

TECH_RULES = [  # (tag, regex); scored by how many times the ticket text matches
    ("#python", r"\.py\b|\bpython3?\b|\bpip\b|pytest"),
    ("#rust", r"\.rs\b|\brust\b|\bcargo\b"),
    ("#bash", r"\.sh\b|\bbash\b|crontab|\bsed\b|\bawk\b"),
    ("#powershell", r"\.ps1\b|powershell|\.cmd\b"),
    ("#javascript", r"\.m?js\b|\bnode\b|javascript|typescript|\.ts\b|\bnpm\b"),
    ("#java", r"\bjava\b|kotlin|android|\.apk\b|gradle"),
    ("#sql", r"\bsql\b|sqlite|mariadb|postgres|mysql"),
    ("#html-css", r"\.html\b|\.css\b|\bcss\b"),
    ("#php", r"\bphp\b"),
    ("#docker", r"docker|compose|container"),
    ("#caddy", r"caddy"),
]
APP_RULES = [  # apps and services; the address's site level (example.com > abyss) also counts
    ("#hermes", r"hermes"), ("#abyss", r"abyss"), ("#novashare", r"novashare|\bdrop\b|intake"),
    ("#auth", r"auth-nuc|sign[- ]?in|passkey|oidc"), ("#actual", r"\bactual\b|budget|simplefin"),
    ("#jellyfin", r"jellyfin"), ("#kavita", r"kavita"), ("#audiobookshelf", r"audiobookshelf"),
    ("#kopia", r"kopia"), ("#gitea", r"gitea"), ("#github", r"github|dependabot"), ("#paperless", r"paperless"),
    ("#n8n", r"\bn8n\b"), ("#litellm", r"litellm|gateway"), ("#ollama", r"ollama"), ("#tandoor", r"tandoor"),
    ("#homebox", r"homebox"), ("#nextcloud", r"nextcloud"), ("#uptime-kuma", r"uptime[- ]kuma|\bkuma\b"),
    ("#proton-pass", r"proton pass|pass-cli"), ("#tailscale", r"tailscale"), ("#cloudflare", r"cloudflare"),
    ("#garden", r"garden|weather"), ("#todo", r"/todo|tickets?\.py|autopilot"), ("#stirling", r"stirling"),
    ("#immich", r"immich"), ("#crowdsec", r"crowdsec"), ("#messagejay", r"messagejay|\bmj-"),
]
SITE_APP = {"sign-in": "auth", "drop": "novashare"}
MACHINE_TAG = {"NUC": "#nuc", "PC": "#pc", "Pi": "#pi", "NAS": "#nas", "All": "#all-machines"}
SEVERITY_TAG = {"P0": "#critical", "P1": "#high", "P2": "#medium", "P3": "#low"}


def _hay(t):
    """Ticket text before History, minus the template's own words: the Verification Gate and checklist are the
    same boilerplate per category (they name docker, pytest, cargo...), so they are not evidence about THIS ticket."""
    keep = [x for x in t["text"].split("## History")[0].splitlines()
            if not x.startswith(("- **Verification Gate:**", "  - [", "- **Verification Checklist:**",
                                 "- **Target Device / Env:**"))]   # env text names "Docker, Caddy" on every NUC ticket
    return " ".join(keep).lower()


def _top(rules, hay, n):
    scored = [(len(re.findall(rx, hay)), tag) for tag, rx in rules]
    return [tag for c, tag in sorted(scored, key=lambda x: -x[0]) if c > 0][:n]


def tech_tags(t):
    """Up to 2 languages/tech with evidence in the ticket text, most mentioned first."""
    return _top(TECH_RULES, _hay(t), 2)


def app_tags(t):
    """Up to 2 apps: the site app from the address first (e.g. #abyss), then the most-mentioned others."""
    a = address(t)
    first = []
    if len(a) > 1 and a[0] == "example.com":
        slug = re.sub(r"[^a-z0-9]+", "-", a[1].split(" (")[0].lower()).strip("-")
        slug = SITE_APP.get(slug, slug)        # same app, one tag: sign-in -> auth, drop -> novashare
        first = ["#" + slug] if slug else []   # "/ (home)" has no letters -> no site app tag
    rest = [x for x in _top(APP_RULES, _hay(t) + " " + " ".join(a).lower(), 3) if x not in first]
    return (first + rest)[:2]


def machine_tags(t):
    """#nuc / #pc / #pi / #nas / #all-machines from Target Device / Env (several when it names several)."""
    env = t["fields"].get("Target Device / Env", "")
    tags = [tag for word, tag in MACHINE_TAG.items() if re.search(rf"\b{word}\b", env)]
    return tags or []


def severity_tag(t):
    return SEVERITY_TAG[t["name"][:2]]


def tag_groups(t, today=None):
    """All tags of a ticket, by group, for the page's filter chips."""
    return {"state": [state_tag(t, today)], "severity": [severity_tag(t)], "kind": kind_tags(t),
            "tech": tech_tags(t), "app": app_tags(t), "machine": machine_tags(t)}


def tags(t, today=None):  # noqa: F811  (replaces the first version: now every group, state first)
    g = tag_groups(t, today)
    return g["state"] + g["severity"] + g["kind"] + g["tech"] + g["app"] + g["machine"]


# --- 1-10 scores (Jason 2026-12-06: "increase the numbers ... for security like the shield and the priority to 10") ---
SEC_BASE = {"SEC": {"P0": 10, "P1": 9, "P2": 7, "P3": 5},       # a security ticket
            "risk": {"P0": 8, "P1": 7, "P2": 5, "P3": 3},       # other category, but tagged #security / #accounts
            "other": {"P0": 6, "P1": 4, "P2": 2, "P3": 1}}
PRI_BASE = {"P0": 10, "P1": 8, "P2": 5, "P3": 2}


def sec_score(t):
    """1-10, 10 = most dangerous; 0 = closed (shown as done). From category, priority and the risk tags."""
    if t["closed"]:
        return 0
    pri, cat = t["name"][:2], t["name"].split("-")[1]
    if cat == "SEC":
        return SEC_BASE["SEC"][pri]
    kinds = kind_tags(t)
    return SEC_BASE["risk" if ("#security" in kinds or "#accounts" in kinds) else "other"][pri]


def pri_score(t, today=None):
    """1-10, 10 = do first. Priority base; +1 when started, +1 more when #unfinished; -1 when blocked."""
    if t["closed"]:
        return 0
    s = PRI_BASE[t["name"][:2]]
    st = state_tag(t, today)
    s += {"#pending": 1, "#unfinished": 2, "#blocked": -1}.get(st, 0)
    return max(1, min(10, s))
