#!/usr/bin/env python3
"""migrate.py SRC OUTDIR - one-time conversion of TODO-ALL.md (T-numbered items) into one file per ticket named
[P0-P3]-[SEC|DB|API|OPS|UI|NET|BAK|DOC]-[short-slug] (2026-12-01).

Jason 12-01: "let us redo the entire ticket system" with Priority + Category + slug names, the fields Target
Device/Env, Affected Files, Reproduction Steps, Acceptance Criteria, Verification Gate, and a checklist. Choices he
made: folder + generated index (974 open tickets are too many for one file), 8 categories (his 5 + NET, BAK, DOC),
"New names only" (no T numbers kept; cross references inside tickets are rewritten to the new names).

Writes OUTDIR/<NAME>.md for open tickets, OUTDIR/closed/<NAME>.md for closed ones, and OUTDIR/../migration-map.tsv
(T-number -> new name; kept outside the tickets folder, only as the record of this one conversion).
Nothing in SRC is changed. Run it again on a fresh copy to redo the conversion.
OUTCOME: see the session README (D:/scratchpad/nuc/session-2026-11-30/README.md, "Ticket system").
"""
import collections
import pathlib
import re
import sys

SRC, OUT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
ITEM = re.compile(r"^- \[( |x|X)\] \*\*(T\d{4,})\*\*\s*((?:\[[^\]]*\])*)\s*(.*)$")
TAGS = re.compile(r"\[([^\]]*)\]")
FIELD = re.compile(r"^([A-Z][A-Za-z]+(?: [a-z]+)?(?: \([^)]*\))?):\s?(.*)$")

CAT_NAMES = {"SEC": "Security", "DB": "Database", "API": "API", "OPS": "Operations", "UI": "Interface",
             "NET": "Network", "BAK": "Backups", "DOC": "Docs"}
ENV = {"NUC": "NUC (Ubuntu x86_64, Docker, Caddy)", "PC": "PC (Windows 11, Docker Desktop, GPU)",
       "Pi": "Pi 5 (Debian arm64, Docker)", "NAS": "NAS (Synology DSM)"}
GATES = {
    "SEC": "`/backend-design:audit` on the changed component, then prove the hole is closed (request without "
           "access gets 401/403, or a scan shows the port closed); gitleaks + secret_scan.py clean",
    "API": "`/backend-design:audit`, the service's own tests (pytest / cargo test / npm test), one real request",
    "DB": "`/backend-design:review-migration` for any schema change; data survives `docker compose restart`; a "
          "backup of it restores",
    "OPS": "`docker compose config -q`, container healthy, `systemctl --failed` empty, logs clean after restart",
    "NET": "status diff before/after (`status_all.sh`), port check from the LAN and the tailnet",
    "BAK": "a restore drill of what changed (restore to a temp folder, compare)",
    "UI": "check on phone and desktop, light and dark; `/better-accessibility` for forms and controls",
    "DOC": "read it through once as Jason would; every command and path in it checked",
}
AUDIT = {"SEC": "Audited with `/backend-design:audit`", "API": "Audited with `/backend-design:audit`",
         "DB": "Checked with `/backend-design:review-migration` (or no schema change)",
         "OPS": "Config validated and service healthy after restart", "NET": "Status diff and port check clean",
         "BAK": "Restore drill passed", "UI": "Checked on phone and desktop", "DOC": "Commands and paths checked"}
# keyword -> category, first match wins (order matters: the most specific first)
RULES = [
    ("BAK", r"\b(backups?|kopia|restore|snapshot|rclone|vault-mirror|disaster|runbook)\b"),
    ("SEC", r"\b(secrets?|passwords?|token|keys?|auth|sign-?in|oidc|sso|login|exposed|cve|vulnerab\w*|"
            r"encrypt\w*|firewall|ufw|crowdsec|clamav|leak\w*|permissions?|2fa|mfa|passkeys?|rotate|"
            r"rotation|csp|cors|rate.?limit\w*|pass-cli|proton pass|virus|malware)\b"),
    ("NET", r"\b(caddy|tailscale|dns|ports?|ddns|duckdns|cloudflare|proxy|tls|https?|certs?|certificate\w*|"
            r"wireguard|vpn|gluetun|lan|subdomains?|domain|ssh|network|relay|haproxy)\b"),
    ("DB", r"\b(sqlite|postgres\w*|database|db|schema|migrations?|mariadb|mysql|redis|wal|tables?)\b"),
    ("UI", r"\b(page|pages|css|mobile|phone|button|layout|dark mode|theme|icons?|pwa|ui|ux|screen|font|"
           r"accessib\w*|menu|form|card|wall|home page)\b"),
    ("API", r"\b(api|endpoints?|routes?|webhooks?|json|requests?|mcp|server\.py|status codes?)\b"),
    ("DOC", r"\b(docs?|guide|readme|handoff|notes?|write down|document\w*|lesson|checklist|career|resume)\b"),
]
TYPE_CAT = {"security": "SEC", "backup": "BAK", "docs": "DOC", "ui": "UI", "docker": "OPS", "money": "DOC",
            "career": "DOC", "people": "DOC"}
STOP = set("a an the and or of to for in on at by with from is are be it its this that these those as into "
           "not no only still now then than so do does doing done every each all any one two three when what "
           "which who why how there their them they his her him we our you your i me my".split())


def category(kind, title, body):
    """Pick one of the 8 tags: a decisive old type first, then keywords in the title, then in the body."""
    if kind in TYPE_CAT:
        return TYPE_CAT[kind]
    for text in (title, body):
        low = text.lower()
        for cat, rx in RULES:
            if re.search(rx, low):
                return cat
    return "OPS"


def slugify(title):
    """Up to 6 meaningful words of the title, lowercase, dash-joined, at most 48 characters."""
    words = [w for w in re.findall(r"[a-z0-9]+", title.lower().replace("'", "")) if w not in STOP]
    slug = ""
    for w in words[:6]:
        if len(slug) + len(w) + 1 > 48:
            break
        slug = f"{slug}-{w}" if slug else w
    return slug or "ticket"


def parse(text):
    """-> list of tickets: dict(old, done, tags, title, area[], fields[(name, value)])."""
    out, h2, h3, h4, cur = [], "", "", "", None
    for line in text.splitlines():
        if line.startswith("## "):
            h2, h3, h4, cur = line[3:].strip(), "", "", None
        elif line.startswith("### "):
            h3, h4, cur = line[4:].strip(), "", None
        elif line.startswith("#### "):
            h4, cur = line[5:].strip(), None
        elif ITEM.match(line):
            m = ITEM.match(line)
            cur = {"old": m.group(2), "done": m.group(1) != " ", "tags": [t.strip() for t in TAGS.findall(m.group(3))],
                   "title": m.group(4).strip(), "area": [x for x in (h2, h3, h4) if x], "fields": []}
            out.append(cur)
        elif cur is not None and line.startswith("  ") and line.strip():
            s = line.strip()
            fm = FIELD.match(s)
            if fm:
                cur["fields"].append([fm.group(1), fm.group(2).strip()])
            elif cur["fields"]:
                cur["fields"][-1][1] += " " + s
            else:
                cur["fields"].append(["Note", s])
        elif line.strip():
            cur = None
    return out


def env_for(area, body):
    """Target device from the computer heading; for "All", from machine names in the text."""
    top = area[0] if area else ""
    if top in ENV:
        return ENV[top]
    hits = [ENV[k] for k in ("NUC", "PC", "Pi", "NAS") if re.search(rf"\b{k}\b", body)]
    return "; ".join(hits) if hits else "All machines (see Affected Files)"


def acceptance(do_text):
    """The 'Done when ...' sentence of the old Do line, if there is one."""
    m = re.search(r"(Done when[^.]*(?:\.[^ ][^.]*)*\.?)", do_text or "")
    return m.group(1).strip() if m else ""


def main():
    tickets = parse(SRC.read_text(encoding="utf-8"))
    names, used = {}, collections.Counter()
    for t in tickets:
        low = [x.lower() for x in t["tags"]]
        pri = next((x.upper() for x in t["tags"] if re.fullmatch(r"(?i)p[0-3]", x)), "P3" if "parked" in low else "P2")
        skip = {"necessary", "optional", "cosmetic", "wish", "easy", "medium", "hard", "rec", "first", "parked"}
        kind = next((x for x in low if x not in skip and not re.fullmatch(r"p[0-3]|\d+(\.\d+)?[mh]", x)), "")
        body = " ".join(v for _, v in t["fields"])
        t["pri"], t["cat"] = pri, category(kind, t["title"], " ".join(v for k, v in t["fields"] if k in
                                                                       ("Where", "Found", "Do")))
        base = f"{pri}-{t['cat']}-{slugify(t['title'])}"
        used[base] += 1
        name = base if used[base] == 1 else f"{base}-{used[base]}"
        t["name"], t["body"] = name, body
        names[t["old"]] = name
        for k, v in t["fields"]:
            if k == "Also covers":
                for o in re.findall(r"T\d{4,}", v):
                    names.setdefault(o, name)
    ref = re.compile(r"\bT\d{4,}\b")

    def fix(s):
        return ref.sub(lambda m: names.get(m.group(0), m.group(0)), s)

    (OUT / "closed").mkdir(parents=True, exist_ok=True)
    counts = collections.Counter()
    for t in tickets:
        low = [x.lower() for x in t["tags"]]
        f = collections.defaultdict(list)
        for k, v in t["fields"]:
            f[k].append(fix(v))
        effort = next((x for x in t["tags"] if re.fullmatch(r"\d+(\.\d+)?[mh]", x)), "?")
        need = next((x for x in low if x in ("necessary", "optional", "cosmetic", "wish")), "necessary")
        level = next((x for x in low if x in ("easy", "medium", "hard")), "medium")
        blocked = f.get("Blocked", [])
        open_asks = []
        asks, answers = f.get("Ask", []), f.get("Answer", [])
        for i, q in enumerate(asks):
            a = answers[i] if i < len(answers) else ""
            open_asks.append(f"  - Q: {q}" + (f"\n    A: {a}" if a else "\n    A: (not answered)"))
        if t["done"]:
            status = "Verified"
        elif blocked and any("(not answered)" in x for x in open_asks):
            status = "Blocked"
        elif "first" in low:
            status = "Next"
        else:
            status = "Open"
        acc = acceptance(" ".join(f.get("Do", [])))
        cat = t["cat"]
        lines = [f"# {t['name']}", "",
                 f"- **Status:** {status}",
                 f"- **Priority / Category:** {t['pri']} — {CAT_NAMES[cat]}",
                 f"- **Title:** {fix(t['title'])}",
                 f"- **Area:** {' / '.join(t['area'])}",
                 f"- **Effort / Need / Difficulty:** {effort} / {need} / {level}" + (" / recommended" if "rec" in low
                                                                                       else ""),
                 f"- **Target Device / Env:** {env_for(t['area'], t['body'])}",
                 f"- **Affected Files:** {' '.join(f.get('Where', [])) or 'Not recorded'}",
                 f"- **Issue:** {' '.join(f.get('Found', [])) or 'Not recorded'}",
                 f"- **Reproduction Steps:** {' '.join(f.get('Repro', [])) or 'Not recorded (migrated 2026-12-01)'}",
                 f"- **Acceptance Criteria:** {acc or 'Not written yet: write one sentence before starting.'}",
                 f"- **Plan:** {' '.join(f.get('Do', [])) or 'Not written yet.'}",
                 f"- **Verification Gate:** {GATES[cat]}"]
        if blocked:
            lines.append(f"- **Blocked by:** {' '.join(blocked)}")
        if open_asks:
            lines += ["- **Questions for Jason:**"] + open_asks
        if f.get("Default"):
            lines.append(f"- **Default if unanswered:** {' '.join(f['Default'])}")
        tick = "x" if t["done"] else " "
        lines += ["- **Verification Checklist:**",
                  f"  - [{tick}] {AUDIT[cat]}",
                  f"  - [{tick}] Acceptance criteria met and tested",
                  f"  - [{tick}] Logged in DONE-LOG.md",
                  f"  - [{tick}] Status set to Verified"]
        hist = []
        for k, vals in f.items():
            if k in ("Where", "Found", "Do", "Blocked", "Ask", "Answer", "Default", "Was"):
                continue
            for v in vals:
                hist.append(f"- {k}: {v}")
        if t["done"]:
            # the /done page dates a closed ticket by its Closed: line: take the old Done: date, else the newest Review
            dates = re.findall(r"20\d\d-\d\d-\d\d", " ".join(f.get("Done", []))) or \
                sorted(re.findall(r"\((20\d\d-\d\d-\d\d)", " ".join(f.get("Review", []))))
            hist.append(f"Closed: ({dates[-1] if dates else '2026-12-01'}) closed before the 2026-12-01 migration")
        if hist:
            lines += ["", "## History", ""] + hist
        dest = OUT / ("closed" if t["done"] else "") / f"{t['name']}.md"
        dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
        counts[(t["pri"], t["cat"], "closed" if t["done"] else status)] += 1
    with open(OUT.parent / "migration-map.tsv", "w", encoding="utf-8") as fh:
        fh.write("old\tnew\n")
        for old, new in sorted(names.items()):
            fh.write(f"{old}\t{new}\n")
    by = collections.Counter()
    for (p, c, s), n in counts.items():
        by[(p, s)] += n
    print("tickets:", len(tickets), "| names unique:", len(set(t["name"] for t in tickets)) == len(tickets))
    print("by priority/status:", dict(sorted(by.items())))
    print("by category:", dict(collections.Counter(t["cat"] for t in tickets)))


if __name__ == "__main__":
    main()
