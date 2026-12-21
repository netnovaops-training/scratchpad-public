#!/usr/bin/env python3
"""scan_findings.py SCAN_DIR MACHINE [--baseline] [--dry] - turn one scan_all.sh run into tickets, NEW findings only.

Ticket P1-SEC-patch-cve-watch-every-machine-container part 9/9 (2026-12-07). Reads what ~/bin/scan_all.sh wrote
(trivy/*.json, <repo>_/gitleaks.json, <repo>_/osv.json, kev.json) and compares with the last run's findings for the
same machine (~/scans/findings-state-<MACHINE>.json). Only findings NOT in the last run become tickets:
    P1  a CVE in CISA's Known Exploited Vulnerabilities list (exploited in the wild), any severity, in any image
    P1  a gitleaks secret finding (rule + file + line; the secret value is never read: Match/Secret are ignored)
    P2  a CRITICAL CVE in an image that has a fixed version (patchable now)
    P2  an OSV dependency advisory with max severity 9.0 or more
One ticket per image or repo per run (the CVEs listed inside), so a bad week makes a handful of tickets, not hundreds.
An open ticket for the same image/repo made by this script gets a note instead of a second ticket.
HIGH CVEs are counted in the run line but never ticketed (thousands; the containers are patched by the Tuesday/OS
update jobs). --baseline records the current findings without making tickets (first run: the 2026-12-06 backlog is
already tracked in its own tickets). --dry prints what it would do. Prints one summary line. Exit 0 = ok.
"""
import glob
import json
import os
import pathlib
import re
import subprocess
import sys

HOME = pathlib.Path.home()
TICKETS = HOME / "nuc-homelab" / "bin" / "tickets.py"
TAG = "[scan]"


def load(p):
    try:
        t = pathlib.Path(p).read_text(encoding="utf-8", errors="replace").strip()
        return json.loads(t) if t else None
    except (OSError, ValueError):
        return None


def collect(scan):
    """-> {key: {kind, prio, where, what}} for every ticket-worthy finding, plus counts."""
    kev = {v["cveID"] for v in (load(f"{scan}/kev.json") or {}).get("vulnerabilities", [])}
    found, highs = {}, 0
    for f in glob.glob(f"{scan}/trivy/*.json"):
        j = load(f)
        if not j:
            continue
        img = j.get("ArtifactName") or os.path.basename(f)[:-5]
        for r in j.get("Results") or []:
            for v in r.get("Vulnerabilities") or []:
                cve, sev = v.get("VulnerabilityID", "?"), v.get("Severity", "")
                what = f"{cve} {v.get('PkgName', '?')} {v.get('InstalledVersion', '?')} -> {v.get('FixedVersion') or 'no fix yet'}"
                if cve in kev:
                    found[f"kev|{img}|{cve}"] = {"prio": "P1", "where": img, "what": what + " (CISA KEV: exploited in the wild)"}
                elif sev == "CRITICAL" and v.get("FixedVersion"):
                    found[f"crit|{img}|{cve}"] = {"prio": "P2", "where": img, "what": what}
                elif sev == "HIGH":
                    highs += 1
    for d in glob.glob(f"{scan}/*_/"):
        repo = os.path.basename(d.rstrip("/"))[:-1]
        for g in load(f"{d}gitleaks.json") or []:
            where = f"{g.get('File', '?')}:{g.get('StartLine', '?')}"
            found[f"leak|{repo}|{g.get('RuleID', '?')}|{where}"] = {"prio": "P1", "where": f"repo {repo}",
                                                                    "what": f"gitleaks {g.get('RuleID', '?')} at {where} (value not shown)"}
        for res in (load(f"{d}osv.json") or {}).get("results", []):
            for p in res.get("packages", []):
                pk = p.get("package", {})
                for grp in p.get("groups", []):
                    try:
                        sev = float(grp.get("max_severity") or 0)
                    except ValueError:
                        sev = 0
                    if sev >= 9.0:
                        ids = ",".join(grp.get("ids", [])[:3])
                        found[f"osv|{repo}|{pk.get('name')}|{ids}"] = {"prio": "P2", "where": f"repo {repo}",
                                                                       "what": f"{pk.get('ecosystem', '?')} {pk.get('name', '?')} {pk.get('version', '?')}: {ids} (severity {sev})"}
    return found, highs


def tickets(*args):
    return subprocess.run([sys.executable, str(TICKETS), *args], capture_output=True, text=True, timeout=120)


def main(argv):
    if len(argv) < 2:
        print(__doc__.splitlines()[0])
        return 1
    scan, machine = argv[0].rstrip("/"), argv[1]
    baseline, dry = "--baseline" in argv, "--dry" in argv
    state_file = HOME / "scans" / f"findings-state-{machine}.json"
    state = load(state_file) or {"keys": [], "tickets": {}}
    found, highs = collect(scan)
    new = {k: v for k, v in found.items() if k not in set(state["keys"])}
    groups = {}
    for k, v in new.items():
        g = groups.setdefault(v["where"], {"prio": "P2", "lines": []})
        g["lines"].append(v["what"])
        if v["prio"] == "P1":
            g["prio"] = "P1"
    made = noted = 0
    if not baseline:
        for where, g in sorted(groups.items()):
            body = f"{len(g['lines'])} new finding(s) from the weekly scan {os.path.basename(scan)} on {machine}: " + "; ".join(sorted(g["lines"])[:25])
            if len(g["lines"]) > 25:
                body += f"; and {len(g['lines']) - 25} more (see {scan})"
            name = state["tickets"].get(f"{machine}|{where}")
            if dry:
                print(f"would {'note' if name else 'open'} {g['prio']} ticket for {where}: {len(g['lines'])} finding(s)")
                continue
            if name and tickets("note", name, body).returncode == 0:
                noted += 1
                continue
            title = f"{TAG} {machine} {where}: {len(g['lines'])} new security finding(s) from the weekly scan"[:150]
            r = tickets("new", g["prio"], "SEC", title, "--env", "NUC" if machine == "NUC" else "PC")
            name = (r.stdout.strip().splitlines() or [""])[-1]
            if r.returncode == 0 and re.match(r"^P\d-[A-Z]+-", name):
                tickets("note", name, body)
                state["tickets"][f"{machine}|{where}"] = name
                made += 1
            else:
                print(f"ticket for {where} FAILED: {r.stderr.strip()[:200]}", file=sys.stderr)
    if not dry:
        state["keys"] = sorted(found)
        state_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
        os.replace(tmp, state_file)
    print(f"{machine} {os.path.basename(scan)}: {len(found)} ticket-worthy findings ({len(new)} new), {highs} HIGH not ticketed; "
          f"tickets opened {made}, noted {noted}{' (baseline: none made)' if baseline else ''}{' (dry run)' if dry else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
