#!/usr/bin/env python3
"""caddy_site_audit.py - which Caddy sites on the NUC are dead (2026-11-28, Jason: "remove non working caddy files:
no image, broken for a long time, or force unnecessary redirects").

For every (site_<name>) snippet in Caddyfile.nuc: its upstreams (reverse_proxy targets), whether each answers a TCP
connect from the NUC, the .com site's status without sign-in, and whether the body only redirects.
Also lists commented-out site blocks (dead text). Read-only. Usage: python3 caddy_site_audit.py
"""
import re, socket, subprocess, urllib.parse
P = "/home/user/nuc-homelab/web/Caddyfile.nuc"
s = open(P, encoding="utf-8").read()
for m in re.finditer(r"^\(site_([a-z0-9_]+)\) \{\n(.*?)^\}", s, re.M | re.S):
    name, body = m.group(1), m.group(2)
    ups = sorted(set(re.findall(r"^\s*reverse_proxy (?:@\S+ )?([^\s{]+)", body, re.M)))
    res = []
    for u in ups:
        x = urllib.parse.urlsplit(u if "://" in u else "tcp://" + u)
        port = x.port or (443 if x.scheme == "https" else 80)
        try:
            socket.create_connection((x.hostname, port), 3).close(); ok = "up"
        except OSError:
            ok = "DOWN"
        res.append(f"{x.hostname}:{port} {ok}")
    host = "example.com" if name == "main" else f"{name}.example.com"
    st = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "12", f"https://{host}/"],
                        capture_output=True, text=True).stdout
    only_redir = not ups and "redir" in body
    print(f"{name:10} com={st} {'REDIR-ONLY ' if only_redir else ''}" + " | ".join(res))
print("commented-out site blocks:", len(re.findall(r"^#\s*[a-z0-9.-]+example\.[a-z.]+(:\d+)?\s*\{", s, re.M)))
