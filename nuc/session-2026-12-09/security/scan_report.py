"""Security scan 2026-12-13: merge Trivy (NUC images) + OSV-Scanner (code base) into one CSV, CVE ids, CISA KEV flag.

Ticket P1-SEC-security-scan-2026-12-13 (Jason: "report there is an issue and feed the CVE number ... focus on
hardening before building more"). Run on the NUC in ~/security-scan/2026-12-13: python3 scan_report.py
Inputs: trivy/*.json, osv.json, kev.json (CISA Known Exploited Vulnerabilities feed, downloaded first).
Outputs: findings.csv (one row per device/target/package/vuln) and summary.txt (counts; KEV first).
OSV rows from copies of the same project (worktrees, Gitea copies, old snapshots) collapse to one row per
package@version+vuln, listing how many lockfiles carry it.
"""
import collections
import csv
import glob
import json
import os

kev = {v["cveID"] for v in json.load(open("kev.json"))["vulnerabilities"]}
rows = []
for f in glob.glob("trivy/*.json"):
    try:
        d = json.load(open(f))
    except Exception:
        continue
    img = d.get("ArtifactName", os.path.basename(f))
    for r in d.get("Results", []) or []:
        for v in r.get("Vulnerabilities", []) or []:
            rows.append({"source": "trivy", "device": "nuc", "target": img, "package": v.get("PkgName"),
                         "installed": v.get("InstalledVersion"), "fixed": v.get("FixedVersion", ""),
                         "id": v.get("VulnerabilityID"), "severity": v.get("Severity"),
                         "kev": "YES" if v.get("VulnerabilityID") in kev else "", "copies": 1,
                         "title": (v.get("Title") or "")[:120]})

osv = collections.defaultdict(lambda: {"copies": 0})
d = json.load(open("osv.json"))
for r in d.get("results", []):
    src = r.get("source", {}).get("path", "")
    for p in r.get("packages", []):
        pk = p["package"]
        groups = {}
        for g in p.get("groups", []):
            for i in g.get("ids", []):
                groups[i] = g.get("max_severity", "")
        for v in p.get("vulnerabilities", []):
            cves = [a for a in [v["id"]] + v.get("aliases", []) if a.startswith("CVE-")]
            vid = cves[0] if cves else v["id"]
            k = (pk["ecosystem"], pk["name"], pk.get("version", ""), vid)
            row = osv[k]
            row.update({"source": "osv", "device": "code", "target": src.replace("/src/", ""), "package":
                        f'{pk["ecosystem"]}:{pk["name"]}', "installed": pk.get("version", ""), "fixed": "",
                        "id": vid, "severity": groups.get(v["id"], ""), "kev": "YES" if set(cves) & kev else "",
                        "title": (v.get("summary") or "")[:120]})
            row["copies"] += 1
rows += list(osv.values())


def sev(r):
    s = str(r["severity"]).upper()
    if s in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
        return s
    try:
        x = float(s)
        return "CRITICAL" if x >= 9 else "HIGH" if x >= 7 else "MEDIUM" if x >= 4 else "LOW"
    except ValueError:
        return "UNKNOWN"


for r in rows:
    r["severity"] = sev(r)
order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "UNKNOWN": 4}
rows.sort(key=lambda r: (r["kev"] != "YES", order[r["severity"]], r["source"], r["target"]))
with open("findings.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["kev", "severity", "id", "source", "device", "target", "package",
                                      "installed", "fixed", "copies", "title"])
    w.writeheader()
    w.writerows(rows)

out = []
for src in ("trivy", "osv"):
    s = [r for r in rows if r["source"] == src]
    out.append(f"{src}: {len(s)} findings, unique ids {len({r['id'] for r in s})}, "
               f"KEV {len({r['id'] for r in s if r['kev']})}, " +
               ", ".join(f"{k} {v}" for k, v in collections.Counter(r['severity'] for r in s).most_common()))
kevrows = [r for r in rows if r["kev"]]
out.append("\nKEV (actively exploited) first:")
for r in kevrows[:40]:
    out.append(f"  {r['id']} {r['severity']} {r['target'][:60]} {r['package']} {r['installed']} -> {r['fixed'] or '?'}")
t = collections.Counter(r["target"] for r in rows if r["source"] == "trivy" and r["severity"] == "CRITICAL")
out.append("\nimages with most CRITICAL:")
out += [f"  {v:4} {k}" for k, v in t.most_common(15)]
open("summary.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
