"""summarize.py - turn one scan_all.sh output folder into a short Markdown summary (counts, worst first).
Usage: python summarize.py OUT_DIR > summary.md
Never prints a secret: gitleaks findings are reported as rule + file + line only (the report is --redact anyway)."""
import collections
import json
import pathlib
import sys

OUT = pathlib.Path(sys.argv[1])


def load(p):
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="replace") or "null")
    except (OSError, ValueError):
        return None


kev = {v["cveID"]: v for v in (load(OUT / "kev.json") or {}).get("vulnerabilities", [])}
print(f"# Scan summary: {OUT}\n")

# --- containers (trivy) ---
rows, kev_hits, fixable = [], [], 0
for f in sorted((OUT / "trivy").glob("*.json")):
    d = load(f)
    if not d:
        continue
    img = d.get("ArtifactName", f.stem)
    c = collections.Counter()
    for r in d.get("Results") or []:
        for v in r.get("Vulnerabilities") or []:
            c[v["Severity"]] += 1
            fixable += bool(v.get("FixedVersion"))
            if v["VulnerabilityID"] in kev:
                kev_hits.append((img, v["VulnerabilityID"], v.get("PkgName"), v.get("InstalledVersion"),
                                 v.get("FixedVersion") or "no fix yet", kev[v["VulnerabilityID"]].get("vulnerabilityName", "")))
    rows.append((c["CRITICAL"], c["HIGH"], img))
rows.sort(reverse=True)
failed = (OUT / "trivy" / "failed.txt").read_text().split() if (OUT / "trivy" / "failed.txt").exists() else []
print(f"## Containers (trivy, HIGH+CRITICAL): {len(rows)} images, "
      f"{sum(r[0] for r in rows)} critical, {sum(r[1] for r in rows)} high, {fixable} with a fixed version; "
      f"{len(failed)} could not be scanned\n")
print("| Critical | High | Image |\n|---:|---:|---|")
for cr, hi, img in rows[:25]:
    if cr or hi:
        print(f"| {cr} | {hi} | {img} |")
print(f"\n### Actively exploited (CISA KEV) found in images: {len(kev_hits)}\n")
for h in sorted(set(kev_hits)):
    print(f"- **{h[1]}** in `{h[2]} {h[3]}` (fix: {h[4]}) - {h[0]} - {h[5]}")
if failed:
    print("\nNot scanned: " + ", ".join(failed))

# --- code ---
print("\n## Code\n")
print("| Repo | Secrets (gitleaks) | Semgrep ERROR | Semgrep WARNING | Vulnerable deps (osv) |\n|---|---:|---:|---:|---:|")
details = []
for d in sorted(p for p in OUT.iterdir() if p.is_dir() and p.name not in ("trivy", "zap")):  # 12-07: zap is not a repo
    gl = load(d / "gitleaks.json") or []
    sg = (load(d / "semgrep.json") or {}).get("results", [])
    sev = collections.Counter(r.get("extra", {}).get("severity", "?") for r in sg)
    osv = load(d / "osv.json") or {}
    vulns = [(p["package"]["name"], p["package"].get("version", "?"), [v["id"] for v in p.get("vulnerabilities", [])])
             for r in osv.get("results", []) for p in r.get("packages", [])]
    nv = sum(len(v[2]) for v in vulns)
    print(f"| {d.name} | {len(gl)} | {sev.get('ERROR', 0)} | {sev.get('WARNING', 0)} | {nv} |")
    details.append((d.name, gl, sg, vulns))
for name, gl, sg, vulns in details:
    if not (gl or sg or vulns):
        continue
    print(f"\n### {name}")
    if gl:
        rules = collections.Counter(g.get("RuleID") for g in gl)
        print("- secrets by rule: " + ", ".join(f"{k} {v}" for k, v in rules.most_common()))
        for g in gl[:15]:
            print(f"  - {g.get('RuleID')} `{g.get('File', '').replace('/src/', '')}:{g.get('StartLine')}`")
    errs = [r for r in sg if r.get("extra", {}).get("severity") == "ERROR"]
    for r in errs[:12]:
        print(f"- semgrep ERROR `{r['check_id'].split('.')[-1]}` `{r['path'].replace('/src/', '')}:{r['start']['line']}`")
    for pkg, ver, ids in vulns[:12]:
        print(f"- dep `{pkg} {ver}`: {', '.join(ids[:5])}{' ...' if len(ids) > 5 else ''}")

# --- live pages (OWASP ZAP baseline, passive), added 2026-12-07 ---
RISK = {"3": "High", "2": "Medium", "1": "Low", "0": "Info"}
zfiles = sorted((OUT / "zap").glob("*.json")) if (OUT / "zap").is_dir() else []
if zfiles:
    print(f"\n## Live pages (OWASP ZAP baseline, passive): {len(zfiles)} pages\n")
    print("| Page | High | Medium | Low | Top alerts |\n|---|---:|---:|---:|---|")
    for f in zfiles:
        d = load(f) or {}
        alerts = [a for site in d.get("site", []) for a in site.get("alerts", [])]
        c = collections.Counter(RISK.get(str(a.get("riskcode")), "?") for a in alerts)
        top = ", ".join(a.get("alert", "") for a in sorted(alerts, key=lambda a: -int(a.get("riskcode", 0)))[:3])
        print(f"| {f.stem} | {c['High']} | {c['Medium']} | {c['Low']} | {top} |")

