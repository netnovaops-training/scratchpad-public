#!/usr/bin/env python3
"""scan_tickets.py - turn one scan_all.sh result folder into tickets (2026-12-07).

Jason's routine (CVE starter pack, 12-06): "anything on the KEV list becomes a ticket", and 12-07: add OWASP.
    scan_tickets.py OUT_DIR --machine NUC|PC [--dry-run]
Rules (one ticket per finding, never one per run, so three scans a week do not pile up duplicates):
  - CISA KEV CVE in any scanned image  -> P1-SEC-kev-<cve>.  Already open: a note only when a NEW image shows it.
    Closed but back: reopened with the images. Text lists image, package, installed and fixed version.
  - OWASP ZAP High alert on a live page -> P2-SEC-zap-<page>-<pluginid>, same open / reopen rule.
  - Medium / Low ZAP alerts, semgrep OWASP hits, secrets, deps: summary.md only (too many to ticket one by one).
Uses ~/nuc-homelab/bin/tickets.py (new / note / reopen); runs on the NUC (the PC copies its folder over first).
Never prints a secret: KEV and ZAP data hold none.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path.home() / "nuc-homelab"
TK = [sys.executable, str(REPO / "bin" / "tickets.py")]


def load(p):
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="replace") or "null")
    except (OSError, ValueError):
        return None


def find(slug):
    """(name, closed?) of the ticket with this slug, or (None, None)."""
    for d, closed in ((REPO / "tickets", False), (REPO / "tickets" / "closed", True)):
        hits = sorted(d.glob(f"P?-*-{slug}.md"))
        if hits:
            return hits[0].stem, closed
    return None, None


def run(args, dry):
    if dry:
        print("DRY", " ".join(args[2:])[:200])
        return ""
    return subprocess.run(TK + args, capture_output=True, text=True, check=True).stdout


def upsert(pri, slug, title, issue, accept, plan, seen_keys, dry):
    """Create, note or reopen one finding's ticket. A note is added only when one of seen_keys is not in the ticket yet."""
    name, closed = find(slug)
    if name is None:
        run(["new", pri, "SEC", title, "--issue", issue, "--accept", accept, "--plan", plan,
             "--env", "NUC + PC (scan_all.sh, Tue/Thu/Sat)", "--effort", "1h", "--slug", slug], dry)
        return "new"
    text = (REPO / "tickets" / ("closed/" if closed else "") / f"{name}.md").read_text("utf-8", "replace")
    if closed:
        run(["reopen", name, f"Scan found it again: {issue}"], dry)
        return "reopened"
    if all(k in text for k in seen_keys):
        return "known"
    run(["note", name, f"Scan: {issue}"], dry)
    return "noted"


def kev_findings(out):
    kev = {v["cveID"]: v for v in (load(out / "kev.json") or {}).get("vulnerabilities", [])}
    hits = {}
    for f in sorted((out / "trivy").glob("*.json")):
        d = load(f) or {}
        img = d.get("ArtifactName", f.stem)
        for r in d.get("Results") or []:
            for v in r.get("Vulnerabilities") or []:
                cve = v.get("VulnerabilityID")
                if cve in kev:
                    hits.setdefault(cve, {"k": kev[cve], "rows": set()})["rows"].add(
                        (img, v.get("PkgName", "?"), v.get("InstalledVersion", "?"), v.get("FixedVersion") or "no fix yet"))
    return hits


def zap_findings(out):
    hits = []
    for f in sorted((out / "zap").glob("*.json")) if (out / "zap").is_dir() else []:
        for site in (load(f) or {}).get("site", []):
            for a in site.get("alerts", []):
                if str(a.get("riskcode")) == "3":
                    hits.append((f.stem, a))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--machine", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    out = pathlib.Path(a.out).expanduser()
    tally = {}
    for cve, h in sorted(kev_findings(out).items()):
        rows = sorted(h["rows"])
        where = "; ".join(f"{a.machine} {img}: {pkg} {inst} (fix {fix})" for img, pkg, inst, fix in rows)
        name = h["k"].get("vulnerabilityName", "")
        r = upsert("P1", "kev-" + cve.lower(), f"{cve} (actively exploited, CISA KEV): {name}"[:140],
                   f"{out.name}: {where}"[:1500],
                   "No scanned image on any machine has this CVE (next scan_all.sh pass shows 0 for it)",
                   "Update or rebuild each listed image to the fixed version; if no fix yet, limit exposure; re-scan",
                   [f"{a.machine} {img}" for img, *_ in rows], a.dry_run)
        tally[r] = tally.get(r, 0) + 1
    for page, al in zap_findings(out):
        pid = re.sub(r"[^0-9a-z]", "", str(al.get("pluginid", "x")).lower())
        slug = ("zap-" + re.sub(r"[^a-z0-9]+", "-", page.lower()).strip("-"))[:40] + "-" + pid
        r = upsert("P2", slug, f"OWASP ZAP High: {al.get('alert', '')} on {page}"[:140],
                   f"{out.name}: {al.get('alert', '')} ({al.get('count', '?')} places). {re.sub('<[^>]+>', ' ', al.get('solution', ''))[:400]}",
                   "ZAP baseline on this page shows no High alert of this kind",
                   "Read the ZAP report in the scan folder, fix the page or its Caddy headers, re-run the baseline",
                   [al.get("alert", "")], a.dry_run)
        tally[r] = tally.get(r, 0) + 1
    print(f"scan_tickets {a.machine} {out.name}: " + (", ".join(f"{k} {v}" for k, v in sorted(tally.items())) or "nothing to ticket"))


if __name__ == "__main__":
    main()
