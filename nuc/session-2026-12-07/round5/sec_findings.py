#!/usr/bin/env python3
"""sec_findings.py - security findings with found / fixed dates, matched to tickets (P2-UI-one-ticket-app-beta round 5,
2026-12-07). Jason 12-07: "a spider graph ... the vuln it fought off ... matching keywords it fixes with times in my
database ... I also have APIs".

    python3 sec_findings.py            cron 04:10: rebuild the findings table from every scan folder + GitHub +
                                       Mozilla Observatory, then up to 25 NVD severity lookups (cached)
    python3 sec_findings.py --ticket ID    print what for_ticket() gives one ticket (no network)
    python3 sec_findings.py --stats        counts per source / corner / severity

Sources (no new scanning: scan_cycle.sh already runs trivy, gitleaks, semgrep, osv-scanner, ZAP Tue/Thu/Sat):
  ~/scans/YYYY-MM-DD[-pc|-kev-final]/   trivy/*.json (images), <repo>_/{osv,semgrep,gitleaks}.json, zap/*.json
  ~/nuc-homelab/audit/github/<repo>.json   GitHub code-scanning + Dependabot alerts (pulled nightly by the PC's gh
      login; no token here); first_seen / fixed_at tracked from day to day
  Mozilla Observatory v2 (public, no key): grade + score per measured page host, once a day
  NVD 2.0 (no key, 1 call per 6.5 s, max 25 a run): severity for CVEs the scanners left without one (cached in `cve`)
Storage: ~/nuc-homelab/tickets.db, tables findings / cve / page_grade (tickets.py db only drops `tickets`; checked
12-07 in tickets_v2.py). first_seen = first scan folder that had it; fixed_at = first later scan of the same machine
that scanned that target and no longer had it (GitHub alerts: the first day the alert left the audit file).
Secrets: gitleaks rows keep rule + file only (the report is --redact; Secret/Match fields are never read).
Corners (spider A): vuln = known vuln with no fixed version yet, uptodate = known vuln a version bump fixes,
code = semgrep / code scanning, secret = gitleaks, page = ZAP alerts + Observatory score.
Score per corner = 100 x 50 / (50 + penalty), penalty = sum of weights of open findings: critical 40, high 20, medium 8, low 3, info 1
(page also capped by the Observatory score). Spider B = the same per severity. Outer edge = clean.
OUTCOME 2026-12-07: see round5/README.md.
"""
import datetime as dt
import json
import pathlib
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request

H = pathlib.Path.home()
DB = H / "nuc-homelab/tickets.db"
SCANS = H / "scans"
LOG = H / "ticket-stats/sec-findings.log"
W = {"CRITICAL": 40, "HIGH": 20, "MEDIUM": 8, "LOW": 3, "INFO": 1}
SEVS = list(W)
CORNERS = [("vuln", "Known vulns"), ("code", "Code faults"), ("secret", "Secrets"), ("page", "Page defenses"),
           ("uptodate", "Up to date")]
SEV_MAP = {"MODERATE": "MEDIUM", "ERROR": "HIGH", "WARNING": "MEDIUM", "NOTE": "LOW", "NEGLIGIBLE": "INFO",
           "UNKNOWN": "", "WARN": "MEDIUM", "INFORMATIONAL": "INFO", "3": "HIGH", "2": "MEDIUM", "1": "LOW", "0": "INFO"}
# image / repo name parts too common to link a finding to a ticket on their own
STOP = {"latest", "ai", "stack", "ai-stack", "server", "app", "nuc", "pc", "main", "docker", "src", "the", "and",
        "home", "web", "api", "data", "test", "tests", "lib", "bin", "build", "public", "static", "stable", "alpine"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS findings (key TEXT PRIMARY KEY, source TEXT, machine TEXT, target TEXT, rule TEXT,
  severity TEXT, corner TEXT, file TEXT, pkg TEXT, version TEXT, fixed_version TEXT, page TEXT, title TEXT, link TEXT,
  first_seen TEXT, last_seen TEXT, fixed_at TEXT, cves TEXT);
CREATE TABLE IF NOT EXISTS cve (id TEXT PRIMARY KEY, severity TEXT, score REAL, summary TEXT, fetched TEXT);
CREATE TABLE IF NOT EXISTS page_grade (host TEXT, date TEXT, grade TEXT, score INT, failed INT, PRIMARY KEY (host, date));
"""


def log(msg):
    """One dated line in the log (never a token or secret)."""
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M} {msg}\n")


def db():
    """Open tickets.db with the round 5 tables."""
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


def load(p):
    """JSON file -> object, or None when missing / empty / broken."""
    try:
        t = p.read_text(encoding="utf-8", errors="replace")
        return json.loads(t) if t.strip() else None
    except (OSError, ValueError):
        return None


def sev(s):
    """Normalise a scanner severity word to CRITICAL / HIGH / MEDIUM / LOW / INFO ('' = unknown)."""
    s = str(s or "").upper()
    s = SEV_MAP.get(s, s)
    return s if s in W else ""


def clean_path(p):
    """Scanner path without the /src/ mount prefix."""
    return re.sub(r"^/?src/", "", str(p or ""))


# ------------------------------------------------------------------ scan folders
def folders():
    """[(folder, machine, date)] oldest first; machine PC for -pc folders, else NUC."""
    out = []
    for d in SCANS.iterdir() if SCANS.is_dir() else []:
        m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(-[a-z-]+)?", d.name)
        if d.is_dir() and m:
            out.append((d, "PC" if (m.group(2) or "").startswith("-pc") else "NUC", m.group(1)))
    return sorted(out, key=lambda x: (x[2], x[0].name))


def read_folder(d, machine):
    """(rows {key: dict}, targets scanned {target}) for one scan folder."""
    rows, targets = {}, set()

    def add(**r):
        r.setdefault("machine", machine)
        rows[r["key"]] = r

    for f in sorted((d / "trivy").glob("*.json")) if (d / "trivy").is_dir() else []:
        j = load(f)
        if not j:
            continue
        img = j.get("ArtifactName", f.stem)
        targets.add(img)
        for res in j.get("Results") or []:
            for v in res.get("Vulnerabilities") or []:
                vid, fix = v.get("VulnerabilityID", ""), v.get("FixedVersion") or ""
                add(key=f"trivy|{machine}|{img}|{vid}|{v.get('PkgName')}", source="trivy", target=img, rule=vid,
                    severity=sev(v.get("Severity")), corner="uptodate" if fix else "vuln", file="", pkg=v.get("PkgName", ""),
                    version=v.get("InstalledVersion", ""), fixed_version=fix, page="", title=(v.get("Title") or vid)[:200],
                    link=v.get("PrimaryURL", ""), cves=vid if vid.startswith("CVE-") else "")
    for rd in sorted(p for p in d.iterdir() if p.is_dir() and p.name.endswith("_")):
        repo = rd.name.rstrip("_")
        targets.add(repo)
        osv = load(rd / "osv.json") or {}
        for r in osv.get("results", []):
            for p in r.get("packages", []):
                pk = p.get("package", {})
                for v in p.get("vulnerabilities", []):
                    fixed = any(e.get("fixed") for a in v.get("affected", []) for rg in a.get("ranges", [])
                                for e in rg.get("events", []))
                    cves = [a for a in [v.get("id", "")] + v.get("aliases", []) if a.startswith("CVE-")]
                    add(key=f"osv|{machine}|{repo}|{v.get('id')}|{pk.get('name')}", source="osv", target=repo,
                        rule=v.get("id", ""), severity=sev((v.get("database_specific") or {}).get("severity")),
                        corner="uptodate" if fixed else "vuln", file=clean_path(r.get("source", {}).get("path")),
                        pkg=pk.get("name", ""), version=pk.get("version", ""), fixed_version="", page="",
                        title=(v.get("summary") or v.get("id", ""))[:200], link=f"https://osv.dev/vulnerability/{v.get('id')}",
                        cves=",".join(cves))
        sg = (load(rd / "semgrep.json") or {}).get("results", [])
        for r in sg:
            path, rule = clean_path(r.get("path")), r.get("check_id", "")
            add(key=f"semgrep|{machine}|{repo}|{rule}|{path}", source="semgrep", target=repo, rule=rule.split(".")[-1],
                severity=sev(r.get("extra", {}).get("severity")) or "LOW", corner="code", file=path, pkg="", version="",
                fixed_version="", page="", title=(r.get("extra", {}).get("message") or rule)[:200].replace("\n", " "),
                link="", cves="")
        for g in load(rd / "gitleaks.json") or []:   # rule + file only: never Secret / Match
            path, rule = clean_path(g.get("File")), g.get("RuleID", "")
            add(key=f"gitleaks|{machine}|{repo}|{rule}|{path}", source="gitleaks", target=repo, rule=rule, severity="HIGH",
                corner="secret", file=path, pkg="", version="", fixed_version="", page="",
                title=f"Possible secret ({rule})", link="", cves="")
    for f in sorted((d / "zap").glob("*.json")) if (d / "zap").is_dir() else []:
        j = load(f) or {}
        targets.add(f"zap:{f.stem}")
        for site in j.get("site", []):
            for a in site.get("alerts", []):
                add(key=f"zap|{f.stem}|{a.get('pluginid')}", source="zap", target=f"zap:{f.stem}", rule=a.get("pluginid", ""),
                    severity=sev(str(a.get("riskcode"))), corner="page", file="", pkg="", version="", fixed_version="",
                    page=f.stem, title=a.get("alert", "")[:200], link="", cves="")
    return rows, targets


def rebuild_scans(c):
    """Recompute every scan-derived finding with first_seen / last_seen / fixed_at from all folders."""
    seen, runs = {}, []   # key -> row with dates; runs = [(machine, date, targets, keys)]
    for d, machine, day in folders():
        rows, targets = read_folder(d, machine)
        runs.append((machine, day, targets, set(rows)))
        for k, r in rows.items():
            if k in seen:
                seen[k]["last_seen"] = max(seen[k]["last_seen"], day)
                if not seen[k]["severity"] and r["severity"]:
                    seen[k]["severity"] = r["severity"]
            else:
                seen[k] = dict(r, first_seen=day, last_seen=day, fixed_at=None)
    for k, r in seen.items():
        later = sorted((day for m, day, tg, keys in runs if m == r["machine"] and day > r["last_seen"]
                        and r["target"] in tg and k not in keys))
        r["fixed_at"] = later[0] if later else None
    c.execute("DELETE FROM findings WHERE source IN ('trivy','osv','semgrep','gitleaks','zap')")
    cols = ["key", "source", "machine", "target", "rule", "severity", "corner", "file", "pkg", "version", "fixed_version",
            "page", "title", "link", "first_seen", "last_seen", "fixed_at", "cves"]
    c.executemany(f"INSERT OR REPLACE INTO findings ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                  [tuple(r.get(k) for k in cols) for r in seen.values()])
    return len(seen), len(runs)


# ------------------------------------------------------------------ network sources
def get(url, headers=None, data=None, timeout=40):
    """GET/POST JSON; raises on HTTP errors."""
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "homelab-sec-findings/1", **(headers or {})},
                                 method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r), r.headers


def github(c):
    """GitHub code-scanning + Dependabot alerts from ~/nuc-homelab/audit/github/<repo>.json (pulled by the nightly
    cycle with the PC's gh login; WAS the GitHub API from the NUC: its token has no alert permission, 403 on all 13
    repos 12-07). The files hold open alerts only, so dates are tracked here: first_seen = first day an alert was in
    the file, fixed_at = first day it was gone from a fresh file of the same repo."""
    today = str(dt.date.today())
    n = gone = 0
    for f in sorted((H / "nuc-homelab/audit/github").glob("*.json")):
        d = load(f) or {}
        repo = d.get("repo") or f.stem
        fresh = str(d.get("fetched", ""))[:10] or today   # the day GitHub was asked
        keys = set()
        for kind, src in (("code_scanning", "github-code-scanning"), ("dependabot", "github-dependabot")):
            for a in d.get(kind) or []:
                k = f"{src}|{repo}|{a.get('url') or a.get('rule')}|{a.get('path')}"
                keys.add(k)
                if kind == "dependabot":
                    row = dict(source=src, rule=a.get("package", ""), corner="uptodate" if a.get("fix") else "vuln",
                               pkg=a.get("package", ""), fixed_version=a.get("fix") or "", title=a.get("summary", "")[:200],
                               cves="")
                else:
                    cv = re.findall(r"CVE-\d{4}-\d+", a.get("rule", "") + " " + a.get("message", ""))
                    pk = re.search(r"Package '([^@']+)@", a.get("message", ""))
                    row = dict(source=src, rule=a.get("rule", ""),
                               corner=("uptodate" if pk else "code") if a.get("tool") == "osv-scanner" else "code",
                               pkg=pk.group(1) if pk else "", fixed_version="", title=(a.get("message") or "")[:200],
                               cves=",".join(dict.fromkeys(cv)))
                old = c.execute("SELECT first_seen FROM findings WHERE key=?", (k,)).fetchone()
                c.execute("INSERT OR REPLACE INTO findings VALUES (" + ",".join("?" * 18) + ")",
                          (k, row["source"], "GitHub", repo, row["rule"], sev(a.get("severity")) or "MEDIUM", row["corner"],
                           a.get("path", ""), row["pkg"], "", row["fixed_version"], "", row["title"], a.get("url", ""),
                           old["first_seen"] if old else fresh, fresh, None, row["cves"]))
                n += 1
        for r in c.execute("SELECT key FROM findings WHERE source LIKE 'github-%' AND target=? AND fixed_at IS NULL",
                           (repo,)).fetchall():
            if r["key"] not in keys:
                c.execute("UPDATE findings SET fixed_at=? WHERE key=?", (fresh, r["key"]))
                gone += 1
    return f"github {n} open alerts, {gone} newly gone"


def observatory(c):
    """Mozilla Observatory grade once a day per measured page host (public API, no key)."""
    sys.path.insert(0, str(H / "nuc-homelab/bin"))
    import page_snap
    today, hosts, done = str(dt.date.today()), sorted({urllib.parse.urlsplit(u).hostname for u in page_snap.PAGES.values()}), 0
    for host in hosts:
        if c.execute("SELECT 1 FROM page_grade WHERE host=? AND date=?", (host, today)).fetchone():
            continue
        try:
            j, _ = get("https://observatory-api.mdn.mozilla.net/api/v2/scan?host=" + urllib.parse.quote(host), data=b"")
        except Exception as e:  # noqa: BLE001
            log(f"observatory {host}: {type(e).__name__}")
            continue
        if j.get("grade"):
            c.execute("INSERT OR REPLACE INTO page_grade VALUES (?,?,?,?,?)",
                      (host, today, j["grade"], int(j.get("score") or 0), int(j.get("tests_failed") or 0)))
            done += 1
        time.sleep(2)
    return f"observatory {done}/{len(hosts)} hosts"


def nvd(c, limit=25):
    """Fill severity for findings that have a CVE and no severity (NVD 2.0, cached; 6.5 s apart: the no-key limit)."""
    todo = [r["cves"].split(",")[0] for r in c.execute(
        "SELECT DISTINCT cves FROM findings WHERE severity='' AND cves!='' AND fixed_at IS NULL")]
    todo = [x for x in dict.fromkeys(todo) if not c.execute("SELECT 1 FROM cve WHERE id=?", (x,)).fetchone()][:limit]
    for cid in todo:
        try:
            j, _ = get("https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=" + cid)
            cv = (j.get("vulnerabilities") or [{}])[0].get("cve", {})
            m = cv.get("metrics", {})
            best = next((m[k][0] for k in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2") if m.get(k)), {})
            data = best.get("cvssData", {})
            desc = next((d["value"] for d in cv.get("descriptions", []) if d.get("lang") == "en"), "")
            c.execute("INSERT OR REPLACE INTO cve VALUES (?,?,?,?,?)", (cid, sev(data.get("baseSeverity") or best.get("baseSeverity")),
                      data.get("baseScore"), desc[:300], str(dt.date.today())))
        except Exception as e:  # noqa: BLE001
            log(f"nvd {cid}: {type(e).__name__}")
        time.sleep(6.5)
    c.execute("""UPDATE findings SET severity = (SELECT cve.severity FROM cve WHERE cve.id = substr(findings.cves, 1,
                 CASE WHEN instr(findings.cves, ',') > 0 THEN instr(findings.cves, ',') - 1 ELSE length(findings.cves) END))
                 WHERE severity='' AND cves!='' AND EXISTS (SELECT 1 FROM cve WHERE cve.id = substr(findings.cves, 1,
                 CASE WHEN instr(findings.cves, ',') > 0 THEN instr(findings.cves, ',') - 1 ELSE length(findings.cves) END)
                 AND cve.severity != '')""")
    return f"nvd {len(todo)} looked up"


# ------------------------------------------------------------------ per ticket
def _ticket_terms(t, brief, page):
    """What a finding can match on: file names, words of the ticket text, packages (keywords), page key + host."""
    import page_snap
    f, text = t["fields"], t["text"].lower()
    files = {pathlib.PurePath(x.strip().strip("`~")).name.lower()
             for x in re.split(r"[;,\s]+", f.get("Affected Files", "") + " " + f.get("Issue", ""))
             if re.search(r"\.[a-z0-9]{1,6}$", x.strip().strip("`"))}
    kws = {k.lower() for k in (brief or {}).get("keywords", [])}
    host = urllib.parse.urlsplit(page_snap.PAGES.get(page) or "").hostname if page else None
    return files, text, kws, host


def _match(r, files, conts, kws, page, host):
    """Why a finding belongs to the ticket ('' = it does not)."""
    if r["file"] and pathlib.PurePath(r["file"]).name.lower() in files:
        return f"same file: {pathlib.PurePath(r['file']).name}"
    if r["pkg"] and r["pkg"].lower() in kws:
        return f"package named in the ticket: {r['pkg']}"
    if page and r["page"] == page:
        return f"same page: {page}"
    if r["source"] == "trivy" and conts:
        # the ticket's own containers (case_page affects, same as Linked tickets) vs the image's app name. WAS any word
        # of the ticket text: "2026" (a tag) and "gitea" matched 36 of 41 tickets (12-07 test)
        parts = [p for p in re.split(r"[/_:@.-]+", r["target"].lower()) if len(p) >= 3 and p not in STOP
                 and re.search(r"[a-z]{3}", p) and not re.fullmatch(r"[0-9a-f]{8,}", p)]
        hit = next((p for p in parts if p in conts), None)
        if hit:
            return f"same container: {hit}"
    return ""


def curve(pen):
    """Penalty -> 0..100, never 0 (WAS 100 - penalty: 1060 had 195 findings and every corner sat at 0, a flat graph)."""
    return round(100 * 50 / (50 + pen))


def _score(rows, on, key):
    """{axis: score} with score = max(0, 100 - weights of findings open on day `on`)."""
    pen = {}
    for r in rows:
        if r["first_seen"] <= on and (r["fixed_at"] is None or r["fixed_at"] > on):
            k = r[key]
            pen[k] = pen.get(k, 0) + W.get(r["severity"] or "MEDIUM", 8)
    return pen


def for_ticket(t, brief, page, created, closed, case=None):
    """The Security section data for one ticket: matched findings + spider A (corners) and B (severity) at open / now."""
    c = db()
    files, _text, kws, host = _ticket_terms(t, brief, page)
    conts = {p for x in ((case or {}).get("affects") or {}).get("containers") or []
             for p in re.split(r"[-_./:]+", str(x).lower()) if len(p) >= 3 and p not in STOP}
    first_scan = (c.execute("SELECT min(first_seen) FROM findings").fetchone()[0]) or str(dt.date.today())
    d0 = max(created or first_scan, first_scan)
    d1 = closed or str(dt.date.today())
    groups = {}   # one CVE in five images = one finding (WAS counted five times: every corner hit 0)
    for r in c.execute("SELECT * FROM findings WHERE first_seen <= ?", (d1,)):
        why = _match(r, files, conts, kws, page, host)
        if not why:
            continue
        gk = r["rule"] if r["corner"] in ("vuln", "uptodate") else (r["rule"], r["file"])
        g = groups.get(gk)
        if g is None:
            groups[gk] = dict(r, why=why, where=[r["target"]])
            continue
        g["where"].append(r["target"])
        g["first_seen"] = min(g["first_seen"], r["first_seen"])
        g["fixed_at"] = None if (g["fixed_at"] is None or r["fixed_at"] is None) else max(g["fixed_at"], r["fixed_at"])
        if W.get(r["severity"], 0) > W.get(g["severity"], 0):
            g["severity"] = r["severity"]
    items = list(groups.values())
    for g in items:
        g["where"] = sorted(set(g["where"]))[:6]
    grade = lambda on: host and c.execute(   # noqa: E731  newest grade on or before the day, else the oldest one
        "SELECT grade, score, date FROM page_grade WHERE host=? ORDER BY (date <= ?) DESC, "
        "CASE WHEN date <= ? THEN date END DESC, date ASC LIMIT 1", (host, on, on)).fetchone()

    def side(on):
        pc, ps = _score(items, on, "corner"), _score(items, on, "severity")
        g = grade(on)
        corners = {k: curve(pc.get(k, 0)) for k, _ in CORNERS}
        if g:
            corners["page"] = min(corners["page"], max(0, min(100, g["score"])))
        return {"date": on, "corners": corners, "severity": {s: curve(ps.get(s, 0)) for s in SEVS},
                "grade": dict(g) if g else None, "open": sum(1 for r in items if r["first_seen"] <= on and
                                                              (r["fixed_at"] is None or r["fixed_at"] > on))}
    rank = {s: i for i, s in enumerate(SEVS)}
    items.sort(key=lambda r: (r["fixed_at"] is not None, rank.get(r["severity"], 2), r["first_seen"]))
    fought = [r for r in items if r["fixed_at"] and d0 <= r["fixed_at"] <= d1]
    keep = ("source", "target", "rule", "severity", "corner", "file", "pkg", "version", "fixed_version", "page", "title",
            "link", "first_seen", "fixed_at", "why", "where")
    return {"at_open": side(d0), "now": side(d1), "closed": bool(closed), "fought_off": len(fought),
            "total": len(items), "items": [{k: r[k] for k in keep} for r in items[:60]],
            "corners": CORNERS, "severities": SEVS, "weights": W, "host": host,
            "first_scan": first_scan, "formula": "score = 100 x 50 / (50 + penalty); penalty per open finding: critical 40, high 20, medium 8, low 3, info 1. Page is also capped by the Mozilla Observatory score. 100 = nothing found."}


def main(a):
    """Cron run or the debug modes."""
    c = db()
    if a[:1] == ["--stats"]:
        for q in ("source", "corner", "severity"):
            print(q, dict(c.execute(f"SELECT {q}, count(*) FROM findings WHERE fixed_at IS NULL GROUP BY {q}").fetchall()))
        print("fixed", c.execute("SELECT count(*) FROM findings WHERE fixed_at IS NOT NULL").fetchone()[0])
        return 0
    if a[:1] == ["--ticket"] and len(a) == 2:
        sys.path.insert(0, str(H / "nuc-homelab/bin"))
        sys.path.insert(0, str(H / "learning-src"))
        import beta_preview
        code, body, _ = beta_preview.ticket_json(int(a[1].lstrip("#")))
        j = json.loads(body)
        f = j.get("findings") or {}
        print(json.dumps({k: f.get(k) for k in ("at_open", "now", "fought_off", "total", "host")}, indent=1))
        for r in f.get("items", [])[:15]:
            print(f"  {r['severity']:8} {r['corner']:8} {r['source']:10} {r['rule'][:28]:28} {r['why']}  {r['first_seen']} -> {r['fixed_at']}")
        return 0
    n, runs = rebuild_scans(c)
    c.commit()
    msg = [f"scans {runs} folders, {n} findings"]
    for fn in (github, observatory, nvd):
        try:
            msg.append(fn(c))
        except Exception as e:  # noqa: BLE001  one source down must not stop the others
            msg.append(f"{fn.__name__} failed: {type(e).__name__}")
        c.commit()
    log("; ".join(msg))
    print("; ".join(msg))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
