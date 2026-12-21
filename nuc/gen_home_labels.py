#!/usr/bin/env python3
"""gen_home_labels.py - draft the home.* labels for every service in ~/nuc-homelab/docker-compose.yml.

Ticket P2-OPS-give-container-home-labels-list-services (NUC step). Read-only on its inputs:
it parses docker-compose.yml with PyYAML (no ${} interpolation, so no secret is ever resolved)
and Caddyfile.nuc (only site names, handle paths and reverse_proxy targets are read; header
values are never kept or printed). It writes docker-compose.labels.yml, an override file that
adds four labels per service:

  home.route    Caddy address that reaches the service's published port, or "internal"
  home.backup   named volumes (and bind folders under /srv or /mnt), or "none"
  home.docs     docs/services/<service>.md (the inventory marks missing pages)
  home.purpose  HAND_PURPOSES line, else first comment line above the service, else "image <name>"

Usage: gen_home_labels.py [--out FILE] [--print]
The override is NOT loaded by ~/bin/dc until added with -f; applying it recreates containers.

Outcome log:
- 2026-12-13 autopilot: first version. Scan alone got 8 of 48 routes wrong (sub-handles,
  address-less blocks); fixed with HAND_ROUTES. Override validated with
  `docker compose -f docker-compose.yml -f docker-compose.labels.yml config -q`. Not applied.
- 2026-12-13 later autopilot (step 2 read-through): purposes were 25 placeholders + 6 wrong
  lines (section banners, a neighbour's comment); added HAND_PURPOSES for all 48. roomcam-view
  route fixed (tailnet via tailscale serve, not internal). Still not applied.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

HOME = Path.home() / "nuc-homelab"
COMPOSE = HOME / "docker-compose.yml"
CADDY = HOME / "web" / "Caddyfile.nuc"

# Routes the Caddyfile scan gets wrong, checked by hand 2026-12-13 against Caddyfile.nuc:
# the first reverse_proxy for a port is often a sub-handle (/__sso) or sits in an
# address-less block (http://:8554, http://:8557) that the host tracker cannot name.
HAND_ROUTES = {
    "actual": "tailnet only: tailscale serve :8443 -> Caddy http://:8554 (3 devices)",
    "prometheus": "tailnet only: Caddy http://:8557, PC GET/HEAD only",
    "auth-nuc": "https://example.com/auth/ (+ forward_auth for every site)",
    "admin-nuc": "https://example.com/admin/people",
    "uptime-kuma": "internal (route /status-old-disabled/ is off)",
    "abyss": "https://abyss.example.com/",
    "homebox": "https://homebox.example.com/",
    "intake": "https://drop.example.com/",
    # compose comment 2026-12-02: "LOOPBACK ONLY; tailnet via `tailscale serve`" (the scan said internal)
    "roomcam-view": "tailnet only: tailscale serve -> loopback port",
}

# Purposes written by hand 2026-12-13 (autopilot read-through, plan step 2). The comment scan
# alone gave 25 of 48 services a placeholder "image <name>", and 6 a WRONG line: the nearest
# comment above a service is often a section banner ("--- SIGN-IN ---" on cloudflared) or the
# tail of the previous service's notes (gitea-proxy got stirling-pdf's, clamav got intake's,
# paperless-redis got paperless-ngx's). Each line below was checked against the compose
# comments and the service's Caddy route. A service missing here falls back to the scan.
HAND_PURPOSES = {
    "vector": "Collects container and host logs and ships them to Loki",
    "stt": "Speech to text (CPU) for voice notes and the helpers",
    "voice": "Voice cloning text to speech (CPU)",
    "crowdsec": "Reads Caddy logs and bans abusive visitor addresses",
    "gluetun-tor": "VPN tunnel that the safe-download containers go out through",
    "tor-browser": "Safe browser for downloads, inside the VPN tunnel",
    "tor-proxy": "Tor SOCKS proxy for Novashare .onion links",
    "download-scan": "Virus-scans finished downloads before anyone opens them",
    "abyss": "One-time, shareable and album links for media (Abyss)",
    "abyss-mounts": "Read-only PC and Pi folders that Abyss Find searches",
    "abyss-rb": "Abyss Stream workers (no ports, internal network)",
    "uptime-kuma": "Uptime checks and alerts for every machine and site",
    "wyoming-piper": "Piper text to speech for the voice assistant",
    "gitea": "Git server: every repo's home copy",
    "gitea-proxy": "Sign-in gate in front of Gitea: only Caddy may send the user header",
    "it-tools": "Handy web tools (converters, encoders, generators)",
    "stirling-pdf": "PDF tools: merge, split, convert, OCR",
    "stirling-pdf-proxy": "Sign-in gate in front of Stirling PDF",
    "diun": "Watches images and says when updates are out",
    "docker-socket-proxy": "Read-only Docker API for diun, crowdsec and the MCP server",
    "paperless-redis": "Job queue for Paperless",
    "paperless-ngx": "Scans and searches household paper",
    "gotenberg": "Turns Office files into PDF for Paperless",
    "gotenberg-web": "Office-to-PDF converter for web pages",
    "tika": "Reads text out of Office files for Paperless",
    "paperless-proxy": "Public share links for single Paperless documents",
    "portainer-agent": "Lets Portainer on the PC manage NUC containers",
    "meilisearch": "Search index behind Find",
    "find": "Household search across files, documents and code",
    "study": "NCLEX-RN revision app",
    "kavita": "EPUB and PDF reader",
    "homebox": "Warranties, receipts and renewal reminders",
    "clamav": "Virus scanner for files coming in through intake",
    "intake": "Novashare: the door files come in through (phone, Telegram, mail)",
    "roomcam": "Room camera: motion clips emailed to Jason",
    "roomcam-view": "Room camera live picture, Record button and clips",
    "roomcam-nas-sync": "Copies room camera events to the NAS (never deletes there)",
    "jellyfin": "Movies, shows, music and live TV",
    "prometheus": "Stores machine metrics for the dashboards",
    "node-exporter": "The NUC's own CPU, memory, disk and network numbers",
    "shlink": "Short links (go.example.com)",
    "caddy-nuc": "The public edge: TLS and routing for every site",
    "cloudflared": "Cloudflare tunnel into the edge",
    "auth-nuc": "Sign-in (passkeys, OIDC issuer, forward_auth for every site)",
    "admin-nuc": "The people admin page (Jason only)",
    "actual": "Actual Budget: household money (tailnet only)",
    "litellm-gw-db": "Database for the LiteLLM gateway",
    "litellm-gw": "Always-on LiteLLM gateway: one door to every AI model",
}


def caddy_routes(text):
    """Map local upstream port -> first public route seen for it ("https://host/path/")."""
    snippet_host = {}
    # site blocks like "http://x.example.com:8545 {" that import (site_x)
    cur_host = None
    for line in text.splitlines():
        m = re.match(r"^(https?://)?([a-z0-9.-]+\.[a-z]+)(:\d+)?\s*(,.*)?\{\s*$", line.strip())
        if m and not line.startswith(("\t", " ")):
            cur_host = m.group(2)
            continue
        m = re.match(r"^\s*import\s+(site_[a-z0-9_]+)", line)
        if m and cur_host:
            snippet_host.setdefault(m.group(1), cur_host)
    routes = {}
    block = None
    path = ""
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        if not line.startswith(("\t", " ")):
            m = re.match(r"^\((site_[a-z0-9_]+)\)\s*\{", line)
            if m:
                block = snippet_host.get(m.group(1))
                path = ""
                continue
            m = re.match(r"^(https?://)?([a-z0-9.-]+\.[a-z]+)(:\d+)?", line)
            if m and line.rstrip().endswith("{"):
                block = m.group(2)
                path = ""
                continue
        m = re.match(r"^\s*(handle_path|handle|route)\s+(/[^\s{]*)", line)
        if m:
            path = m.group(2).rstrip("*")
        m = re.search(r"reverse_proxy\s+(@\S+\s+)?127\.0\.0\.1:(\d+)", line)
        if m and block:
            routes.setdefault(int(m.group(2)), "https://%s%s" % (block, path or "/"))
    return routes


def purpose_comments(text):
    """Map service name -> first comment line directly above it (or inside its head)."""
    out = {}
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^  ([A-Za-z0-9_.-]+):\s*$", line)
        if not m:
            continue
        j = i - 1
        comment = []
        while j >= 0 and lines[j].strip().startswith("#"):
            comment.insert(0, lines[j].strip().lstrip("#").strip())
            j -= 1
        text_c = next((c for c in comment if len(c) > 12 and not set(c) <= set("-=")), "")
        if text_c:
            out[m.group(1)] = text_c[:110]
    return out


def host_ports(svc):
    ports = []
    for p in svc.get("ports", []) or []:
        if isinstance(p, dict):
            if p.get("published"):
                ports.append(int(str(p["published"]).split("-")[0]))
            continue
        parts = str(p).split("/")[0].split(":")
        if len(parts) >= 2 and parts[-2].isdigit():
            ports.append(int(parts[-2]))
    return ports


def backups(svc):
    keep = []
    for v in svc.get("volumes", []) or []:
        src = v.get("source") if isinstance(v, dict) else str(v).split(":")[0]
        if not src:
            continue
        if not src.startswith(("/", ".", "~", "$")):
            keep.append(src)
        elif src.startswith(("/srv", "/mnt", "./", "/home/user")) and not src.endswith(
                (".yml", ".yaml", ".conf", ".json", ".py", ".sh", "Caddyfile.nuc", ".toml", ".ini")):
            # bind folders hold data too (actual was "none" before this, 2026-12-13);
            # single config/code files are in git, so they are left out
            keep.append(src)
    return ",".join(dict.fromkeys(keep)) or "none"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HOME / "docker-compose.labels.yml"))
    ap.add_argument("--print", action="store_true", help="print service, route, backup only")
    a = ap.parse_args()
    ctext = COMPOSE.read_text()
    data = yaml.safe_load(ctext)
    routes = caddy_routes(CADDY.read_text())
    purposes = purpose_comments(ctext)
    out = {"services": {}}
    for name, svc in data["services"].items():
        if "retired" in (svc.get("profiles") or []):
            continue
        route = "internal"
        if svc.get("network_mode") == "host" and name.startswith("caddy"):
            route = "edge (:80/:443)"
        for p in host_ports(svc):
            if p in routes:
                route = routes[p]
                break
        route = HAND_ROUTES.get(name, route)
        image = str(svc.get("image", "build")).split("@")[0]
        labels = {
            "home.route": route,
            "home.backup": backups(svc),
            "home.docs": "docs/services/%s.md" % name,
            "home.purpose": HAND_PURPOSES.get(name) or purposes.get(name, "image " + image),
        }
        out["services"][name] = {"labels": labels}
        if a.print:
            print("%-28s %-50s %s" % (name, route, labels["home.backup"][:60]))
    header = ("# docker-compose.labels.yml - home.* labels (P2-OPS-give-container-home-labels-list-services).\n"
              "# Generated by gen_home_labels.py; draft values, edit by hand after reading through.\n"
              "# Not loaded by ~/bin/dc yet: applying it recreates every container (quiet time only).\n")
    Path(a.out).write_text(header + yaml.safe_dump(out, sort_keys=False, width=200))
    print("wrote %s: %d services" % (a.out, len(out["services"])), file=sys.stderr)


if __name__ == "__main__":
    main()
