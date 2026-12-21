"""extract_pack.py - pull the facts for the CVE starter pack out of scan_all.sh folders (one or more).
Usage: python extract_pack.py OUT_DIR [OUT_DIR ...] > pack.json
Keeps: database images (trivy), Rust crates (osv, crates.io) and JavaScript packages (osv, npm), one row per
advisory with id, summary, severity, fixed version and every repo/image it was found in."""
import json
import pathlib
import sys

DB = ("postgres", "mariadb", "mysql", "redis", "valkey", "meili", "mongo")
out = {"db": {}, "rust": {}, "js": {}}


def load(p):
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="replace") or "null")
    except (OSError, ValueError):
        return None


def fixed(v, name):
    for a in v.get("affected", []):
        if a.get("package", {}).get("name") == name:
            for r in a.get("ranges", []):
                for e in r.get("events", []):
                    if "fixed" in e:
                        return e["fixed"]
    return "none listed"


for root in map(pathlib.Path, sys.argv[1:]):
    machine = "NUC" if "home/server" in str(root) else "PC"
    for f in (root / "trivy").glob("*.json"):
        d = load(f)
        if not d or not any(k in d.get("ArtifactName", "") for k in DB):
            continue
        img = d["ArtifactName"]
        for r in d.get("Results") or []:
            for v in r.get("Vulnerabilities") or []:
                key = (v["VulnerabilityID"], v["PkgName"])
                row = out["db"].setdefault("|".join(key), {
                    "id": v["VulnerabilityID"], "pkg": v["PkgName"], "installed": v.get("InstalledVersion"),
                    "fixed": v.get("FixedVersion") or "none yet", "severity": v["Severity"],
                    "title": v.get("Title", ""), "where": []})
                tag = f"{machine} {img} ({r['Target'].split(' ')[0]})"
                if tag not in row["where"]:
                    row["where"].append(tag)
    for d in (p for p in root.iterdir() if p.is_dir() and p.name != "trivy"):
        osv = load(d / "osv.json") or {}
        for res in osv.get("results", []):
            for p in res.get("packages", []):
                eco = p["package"].get("ecosystem")
                kind = {"crates.io": "rust", "npm": "js"}.get(eco)
                if not kind:
                    continue
                sev = {g["ids"][0]: g.get("max_severity", "") for g in p.get("groups", []) if g.get("ids")}
                for v in p.get("vulnerabilities", []):
                    name = p["package"]["name"]
                    row = out[kind].setdefault(f"{v['id']}|{name}", {
                        "id": v["id"], "aliases": [a for a in v.get("aliases", []) if a.startswith("CVE")],
                        "pkg": name, "installed": p["package"].get("version"), "fixed": fixed(v, name),
                        "cvss": sev.get(v["id"], ""), "title": v.get("summary", ""), "where": []})
                    tag = f"{machine} {d.name.rstrip('_')}"
                    if tag not in row["where"]:
                        row["where"].append(tag)
json.dump({k: list(v.values()) for k, v in out.items()}, sys.stdout, indent=1)
