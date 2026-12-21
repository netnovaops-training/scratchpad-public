#!/usr/bin/env python3
"""inventory.py - write docs/INVENTORY.md from the home.* labels on the NUC and the Pi.

Ticket P3-DOC-generated-inventory-page-service-machine-port (child of the tracker
P2-DOC-tie-docs-together-docs-next-code). Labels come from P2-OPS-give-container-home-labels-list-services.

Run on the NUC:
    python3 ~/nuc-homelab/bin/inventory.py                 # writes ~/nuc-homelab/docs/INVENTORY.md
    python3 ~/nuc-homelab/bin/inventory.py --out /tmp/x.md # test run
    python3 ~/nuc-homelab/bin/inventory.py --drafts        # fill empty NUC values from the
                                                           # not-yet-applied docker-compose.labels.yml drafts

Read-only: it runs `docker ps` (NUC, and the Pi over SSH) and reads YAML files; it never starts,
stops or changes a container. The page is generated: never edit INVENTORY.md, fix the labels
in the compose file instead. A missing label shows "-"; a home.docs page that does not exist
yet shows "missing: <path>", so every gap is visible on the page and in the printed count.

Not covered: the PC. The NUC's key into the PC only allows start/status/health
(see nuc-leads-pc-maintenance), so the PC section says "not collected" until a PC-side drop exists.

Outcome log:
- 2026-11-16: first draft (todo-code, learning-src/inventory.py) test-ran to /tmp: 63 containers,
  all "-" (no labels existed).
- 2026-12-13 autopilot: moved into ~/nuc-homelab/bin (git + Kopia). Pi SSH port changed 1143 -> 850:
  on 2026-12-13 port 1143 answered "Connection refused" and 850 answered (ticket
  P2-DOC-pi-5-ssh-moved-1143-850). Added the docs-page existence check (only
  docs/services/tickets.md existed that day) and --drafts (labels drafted, not applied yet).
"""
import argparse
import subprocess
from datetime import datetime
from pathlib import Path

try:
    import yaml  # only needed for --drafts
except ImportError:  # pragma: no cover
    yaml = None

REPO = Path.home() / "nuc-homelab"
FIELDS = ("route", "backup", "docs", "purpose")
FMT = ("{{.Names}}\t{{.State}}"
       + "".join('\t{{.Label "home.%s"}}' % f for f in FIELDS)
       + '\t{{.Label "com.docker.compose.project.working_dir"}}\t{{.Label "com.docker.compose.service"}}')
NCOL = 8
# Pi 5 SSH moved 1143 -> 850 (found 2026-12-13: 1143 refused, 850 answered). BatchMode: never prompt.
PI = ["ssh", "-p", "850", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "jason@100.64.0.11"]


def docker_rows(prefix):
    """Return one padded list per container (name, state, 4 labels, workdir, service); None if unreachable."""
    if prefix:
        cmd = prefix + ["docker ps -a --format '" + FMT + "'"]
    else:
        cmd = ["docker", "ps", "-a", "--format", FMT]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if res.returncode != 0:
        return None
    return [(line.split("\t") + [""] * NCOL)[:NCOL] for line in sorted(res.stdout.splitlines()) if line.strip()]


def load_drafts(workdir, cache):
    """Return {service: {field: value}} from <workdir>/docker-compose.labels.yml, cached; {} if none."""
    if workdir in cache:
        return cache[workdir]
    out = {}
    path = Path(workdir) / "docker-compose.labels.yml" if workdir else None
    if yaml and path and path.is_file():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for svc, body in (data.get("services") or {}).items():
            labels = (body or {}).get("labels") or {}
            out[svc] = {f: str(labels.get("home." + f, "")) for f in FIELDS}
    cache[workdir] = out
    return out


def cell(value):
    """Table cell: '-' for an empty value; pipes and newlines escaped so a value cannot break the table."""
    return value.replace("|", "\\|").replace("\n", " ") if value else "-"


def docs_cell(docs):
    """Link to the docs page if it exists under the repo, else 'missing: <path>' (or '-' if no label)."""
    if not docs:
        return "-", False
    if (REPO / docs).is_file():
        return f"[{docs}]({docs.removeprefix('docs/')})", True
    return f"missing: {cell(docs)}", False


def section(machine, rows, drafts_on, cache, counts):
    """Markdown lines for one machine; updates counts in place."""
    if rows is None:
        return [f"## {machine}", "", "Not reachable this run (docker ps failed or timed out).", ""]
    lines = [f"## {machine} ({len(rows)} containers)", "",
             "| Container | State | Reached at | Backed up | Docs | Purpose |", "|---|---|---|---|---|---|"]
    for name, state, route, backup, docs, purpose, workdir, service in rows:
        vals = {"route": route, "backup": backup, "docs": docs, "purpose": purpose}
        drafted = False
        if drafts_on and not machine.startswith("Pi"):
            d = load_drafts(workdir, cache).get(service, {})
            for f in FIELDS:
                if not vals[f] and d.get(f):
                    vals[f], drafted = d[f], True
        doc, page_ok = docs_cell(vals["docs"])
        counts["total"] += 1
        counts["no_route"] += not vals["route"]
        counts["no_page"] += not page_ok
        counts["drafted"] += drafted
        label = f"{name} (draft)" if drafted else name
        lines.append(f"| {cell(label)} | {cell(state)} | {cell(vals['route'])} | {cell(vals['backup'])} "
                     f"| {doc} | {cell(vals['purpose'])} |")
    lines.append("")
    return lines


def main():
    """Collect both machines, write the page, print one count line."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=REPO / "docs" / "INVENTORY.md")
    ap.add_argument("--drafts", action="store_true", help="fill empty NUC labels from docker-compose.labels.yml drafts")
    args = ap.parse_args()

    counts = {"total": 0, "no_route": 0, "no_page": 0, "drafted": 0}
    cache = {}
    body = []
    body += section("NUC", docker_rows(None), args.drafts, cache, counts)
    body += section("Pi 5", docker_rows(PI), args.drafts, cache, counts)
    body += ["## PC", "", "Not collected: the NUC's key into the PC only allows start/status/health.", ""]

    head = ["# Inventory", "",
            f"Generated {datetime.now():%Y-%m-%d %H:%M} by `bin/inventory.py` from the `home.*` container labels. "
            "Do not edit: fix the labels in the compose file.", "",
            f"**{counts['total']} containers: {counts['no_route']} without a route, "
            f"{counts['no_page']} without a docs page.**"
            + (f" {counts['drafted']} rows use draft labels (not applied yet)." if args.drafts else ""), ""]
    args.out.write_text("\n".join(head + body), encoding="utf-8")
    print(f"{counts['total']} containers, {counts['no_route']} without a route, {counts['no_page']} without a docs page,"
          f" {counts['drafted']} from drafts -> {args.out}")


if __name__ == "__main__":
    main()
