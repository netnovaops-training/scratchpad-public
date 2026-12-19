#!/usr/bin/env python3
"""gen_home_labels_pc.py - draft the home.* labels for the PC ai-stack (supernova).

Ticket P2-OPS-give-container-home-labels-list-services (PC step; the NUC step is
nuc/gen_home_labels.py). Read-only on its inputs: it parses docker-compose.yml and
docker-compose.web.yml with PyYAML (no ${} interpolation, so no secret is ever resolved)
and web/Caddyfile (only site names, handle paths and reverse_proxy <service>:<port>
targets are read; header values are never kept or printed). It writes
docker-compose.labels.yml next to them, an override that adds four labels per service:

  home.route    "PC Caddy <site><path>" for the first handle that proxies to the service
                (public traffic reaches the PC Caddy through the NUC Caddy), or "internal"
  home.backup   named volumes and writable bind folders, or "none"
  home.docs     docs/services/<service>.md in the ai-stack repo
  home.purpose  HAND_PURPOSES line, else first comment line above the service, else "image <name>"

Usage: python gen_home_labels_pc.py [--stack DIR] [--out FILE] [--print]
The override is NOT loaded by anything yet. Applying it means
`docker compose -f docker-compose.yml -f docker-compose.web.yml -f docker-compose.labels.yml up -d`,
which recreates every container (quiet time only, after the NUC apply).

docker-compose.cpu.yml is left out: it is the CPU-only alternative to docker-compose.yml
(uses the !reset tag), not part of the running stack (2026-12-13: all 44 compose
containers carry config_files = docker-compose.yml + docker-compose.web.yml).

Outcome log:
- 2026-12-13 autopilot: first version. 54 of 58 services (4 retired skipped); merged
  config -q rc=0 and compose merges these dict labels onto the existing list-form
  ai-stack.role labels (kept as purpose fallback). Path fixes: @matcher handles, the
  {$ADMIN_PATH:/admin} placeholder, a service-named path beats the first hit. Not applied. Routes are the PC Caddy's own
  site names (zapto/duckdns); the public example.com names live on the NUC Caddy,
  so a read-through (plan step 2 for the PC) still has to map them and fix purposes.
- 2026-12-13 14:30 autopilot read-through: public_route() maps routes to the public
  example.com names the NUC Caddy forwards (checked against Caddyfile.nuc); routes the
  NUC does not forward say "PC only", studio says offline. 3 authentik purposes written by hand.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

STACK = Path(r"C:/Jasons New Site/www/ai-stack")
FILES = ["docker-compose.yml", "docker-compose.web.yml"]
SKIP_PATHS = ("/__sso", "/sso", "/auth", "/healthz")

# Filled by the read-through (plan step 2), like HAND_PURPOSES in the NUC generator.
HAND_ROUTES = {
    # 2026-12-13: the scan picked sub-handles for these two (checked against web/Caddyfile)
    "audiobookshelf": "PC Caddy pc.home.arpa/audiobookshelf",
    "landing": "PC Caddy pc.home.arpa/ (also /garden /portfolio /dashboard /jason/)",
    # 2026-12-13 14:35: the PC Caddy only has tandoor under :9445/api/, but the NUC site
    # tandoor.example.com forwards all of it (plus /api/* and /media/*) to the PC.
    "tandoor": "https://tandoor.example.com/",
}
# 2026-12-13 14:30 read-through: these three had only "image <name>" (no ai-stack.role label,
# no comment above them). Authentik runs but is nearly empty; the household sign-in is the
# Rust auth service on the NUC (memory household-oidc-issuer).
HAND_PURPOSES = {
    "authentik-redis": "authentik cache and task queue (Redis)",
    "authentik-server": "authentik web + API server (identity provider, nearly empty; real sign-in is the NUC auth service)",
    "authentik-worker": "authentik background worker (outposts, emails, scheduled tasks)",
}

# 2026-12-18 20:25 autopilot: two services carry profiles ["retired"] but still RUN on the PC
# (docker ps: mom + homepage "Up 28 hours", hashes match the compose file). Skipping them left
# two empty home.route values, so the ticket's acceptance check ("no empty route") could never
# pass on the PC. Default taken (labels only, reversible): label them, do not stop them.
# mom is in real use: NUC (site_main) handle_path /mama/* forwards to it, and Jason said on
# 2026-11-19 "Leave mom"; its "retired" profile looks stale. homepage was replaced on 11-04 by
# the NUC wall (/home); whether to stop it is Jason's call (ticket question).
RUNNING_RETIRED = {"mom", "homepage"}
HAND_ROUTES.update({
    "mom": "https://example.com/mama/",
    "homepage": "none: retired 2026-11-04 (dashboard. is the NUC wall /home now); still running",
})
HAND_PURPOSES.update({
    "mom": "Mom's Tech Help (/mama): answers tech questions, known fixes first",
    "homepage": "old Homepage dashboard (retired 2026-11-04, replaced by the NUC wall)",
})

# Public front door, read from the NUC Caddyfile.nuc on 2026-12-13 14:25 with a one-off
# parser (site block or (site_x) snippet + handle path for every reverse_proxy https://100.64.0.13).
# The PC Caddy still names its sites example.org / *.home.example.net, but
# people reach them as example.com/<path> and <name>.example.com. Paths in the PC
# Caddy that the NUC does NOT forward (/casey/actions/, /ability, :9445/api/, nights.) are
# labelled "PC only" so the gap shows instead of a public address that 404s.
NUC_MAIN_PATHS = ("/audiobookshelf", "/dashboard", "/engine", "/files/", "/jason/", "/kitchen/",
                  "/legacy/", "/pi/", "/portainer/", "/portfolio", "/recipe/", "/admin/")
NUC_SUBDOMAINS = ("llm", "cloud", "office", "collage", "tandoor")
NUC_OFFLINE = {"studio": "offline: NUC Caddy answers 503 for studio.example.com since 2026-11-24"}


def public_route(route):
    """Turn 'PC Caddy <pc site><path>' into the public address the NUC Caddy serves, or 'PC only: ...'."""
    m = re.match(r"PC Caddy (\S+?)(/.*)?$", route)
    if not m:
        return route  # "internal" and the caddy edge line stay as they are
    site, path = m.group(1), m.group(2) or "/"
    # 2026-12-18 20:30: the PC Caddy renamed its main site to pc.home.arpa on 12-17 (zapto.org is
    # dead; the NUC reaches the PC by that private name). Without this line a regen turned 14
    # public example.com routes into "PC only" (seen in the diff before swapping; not swapped).
    if site in ("example.org", "pc.home.arpa"):
        if path.startswith("/ ") or path == "/" or path.startswith(NUC_MAIN_PATHS):
            return "https://example.com" + path
    sub = site.split(".")[0]
    if site.endswith(".home.example.net"):
        if sub in NUC_OFFLINE:
            return NUC_OFFLINE[sub]
        if sub in NUC_SUBDOMAINS:
            return "https://%s.example.com%s" % (sub, path)
    return "PC only: %s%s (no NUC Caddy route, 2026-12-13)" % (site, path)


def caddy_routes(text, services):
    """Map service name -> 'PC Caddy <site><path>' from reverse_proxy <svc>:<port> lines.

    Snippets "(name) {" and commented lines are skipped. A handle under /__sso or /auth is
    only used when the service has no other route.
    """
    routes, fallback = {}, {}
    site, path = None, ""
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        if not line.startswith(("\t", " ")) and line.rstrip().endswith("{"):
            head = line.strip().rstrip("{").strip()
            site = None if head.startswith("(") else head.split(",")[0].strip()
            path = ""
            continue
        m = re.match(r"^\s*(handle_path|handle|route)\s+(\S+)", line)
        if m and m.group(2) != "{":
            # "@guarded" is a named matcher, not a path; {$ADMIN_PATH:/admin} -> its default
            path = "" if m.group(2).startswith("@") else m.group(2).rstrip("*")
            path = re.sub(r"\{\$[A-Z_]+:([^}]*)\}", r"\1", path)
        elif re.match(r"^\s*handle\s*\{", line):
            path = ""
        m = re.search(r"reverse_proxy\s+(@\S+\s+)?([A-Za-z0-9_.-]+):(\d+)", line)
        if m and site and m.group(2) in services:
            where = "PC Caddy %s%s" % (site, path or "/")
            svc = m.group(2)
            target = fallback if path.startswith(SKIP_PATHS) else routes
            # a path that names the service beats the first hit (portainer's first
            # handle is /timeout.html, audiobookshelf's is /audiobookshelf/auth)
            if svc not in target or (svc.split("-")[0] in path and svc.split("-")[0] not in target[svc]):
                target[svc] = where
    for k, v in fallback.items():
        routes.setdefault(k, v)
    return routes


def purpose_comments(text):
    """First real comment line directly above each 2-space-indented service key."""
    out = {}
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^  ([A-Za-z0-9_.-]+):\s*$", line)
        if not m:
            continue
        j, comment = i - 1, []
        while j >= 0 and lines[j].strip().startswith("#"):
            comment.insert(0, lines[j].strip().lstrip("#").strip())
            j -= 1
        c = next((c for c in comment if len(c) > 12 and not set(c) <= set("-=")), "")
        if c:
            out[m.group(1)] = c[:110]
    return out


def role_label(svc):
    """The existing ai-stack.role label (list or dict form), used as a purpose fallback."""
    lab = svc.get("labels") or {}
    if isinstance(lab, list):
        lab = dict(x.split("=", 1) for x in lab if "=" in x)
    return str(lab.get("ai-stack.role", "")).strip()


def backups(svc):
    """Named volumes plus writable bind folders; read-only and single config files are skipped."""
    keep = []
    for v in svc.get("volumes", []) or []:
        if isinstance(v, dict):
            src, ro = v.get("source"), v.get("read_only")
        else:
            parts = str(v).split(":")
            # Windows drive letters ("D:/x:/data") split into extra parts
            if len(parts) >= 3 and len(parts[0]) == 1:
                parts = [parts[0] + ":" + parts[1]] + parts[2:]
            src, ro = parts[0], parts[-1] == "ro"
        if not src or ro or src.startswith("/var/run") or "docker.sock" in src:
            continue
        last = src.rstrip("/").split("/")[-1]
        if last == "Caddyfile" or "." in last[1:]:
            continue  # single files (PENDING.md, *.yml) are in git, not data folders
        keep.append(src)
    return ",".join(dict.fromkeys(keep)) or "none"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stack", default=str(STACK))
    ap.add_argument("--out")
    ap.add_argument("--print", action="store_true", help="print service, route, backup only")
    a = ap.parse_args()
    stack = Path(a.stack)
    services, purposes = {}, {}
    for f in FILES:
        text = (stack / f).read_text(encoding="utf-8")
        services.update(yaml.safe_load(text).get("services", {}))
        purposes.update(purpose_comments(text))
    routes = caddy_routes((stack / "web" / "Caddyfile").read_text(encoding="utf-8"), services)
    out = {"services": {}}
    for name, svc in services.items():
        if "retired" in (svc.get("profiles") or []) and name not in RUNNING_RETIRED:
            continue
        route = public_route(HAND_ROUTES.get(name) or routes.get(name, "internal"))
        if name == "caddy":
            route = HAND_ROUTES.get(name, "PC edge: :443 behind the NUC Caddy")
        image = str(svc.get("image", "build")).split("@")[0]
        labels = {
            "home.route": route,
            "home.backup": backups(svc),
            "home.docs": "docs/services/%s.md" % name,
            "home.purpose": (HAND_PURPOSES.get(name) or role_label(svc)
                             or purposes.get(name, "image " + image)),
        }
        out["services"][name] = {"labels": labels}
        if a.print:
            print("%-22s %-55s %s" % (name, route[:55], labels["home.backup"][:50]))
    header = ("# docker-compose.labels.yml - home.* labels (P2-OPS-give-container-home-labels-list-services).\n"
              "# Generated by D:/scratchpad/tools/gen_home_labels_pc.py; draft values, edit after reading through.\n"
              "# Not loaded yet: applying it recreates every container (quiet time only). Apply with\n"
              "# docker compose -f docker-compose.yml -f docker-compose.web.yml -f docker-compose.labels.yml up -d\n")
    dest = Path(a.out) if a.out else stack / "docker-compose.labels.yml"
    dest.write_text(header + yaml.safe_dump(out, sort_keys=False, width=200), encoding="utf-8")
    print("wrote %s: %d services" % (dest, len(out["services"])), file=sys.stderr)


if __name__ == "__main__":
    main()
