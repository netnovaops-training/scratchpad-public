#!/usr/bin/env python3
"""caddy_404s.py - which links on our sites answered 404 lately, who hit them and when (afk 2026-12-09).

Three runs on 12-09 counted these by hand from `docker logs caddy-nuc` (dead /money tile, /robin/ invite, /mom/guide.pdf,
old /home-beta bookmarks). This prints one line per host + path: count, first and last time (local), and the
browser family of the last hit, busiest first. Query strings are dropped (they can carry tokens); nothing is written.
Run: ~/nuc-homelab/bin/caddy_404s.py [HOURS=24] [--all]   (--all: also asset files .js .css .webp .woff2 .json)
"""
import collections
import json
import subprocess
import sys
import time

ASSET = (".js", ".css", ".webp", ".png", ".woff2", ".json", ".ico", ".svg", ".map")


def browser(ua):
    """Short browser family from a User-Agent, never the full string."""
    ua = ua or ""
    for key, name in (("Android", "Android"), ("iPhone", "iPhone"), ("Windows", "Windows"), ("Mac OS", "Mac"),
                      ("curl", "curl"), ("python", "script"), ("bot", "bot"), ("Bot", "bot")):
        if key in ua:
            return name
    return "other"


def main(argv):
    hours = next((int(a) for a in argv if a.isdigit()), 24)
    show_all = "--all" in argv
    out = subprocess.run(["docker", "logs", "--since", f"{hours}h", "caddy-nuc"], capture_output=True, text=True,
                         errors="replace", timeout=120)
    hits = collections.defaultdict(list)
    for line in (out.stdout + out.stderr).splitlines():
        if '"status":404' not in line or not line.startswith("{"):
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        req = e.get("request") or {}
        path = (req.get("uri") or "").split("?", 1)[0]
        if not show_all and path.lower().endswith(ASSET):
            continue
        ua = ((req.get("headers") or {}).get("User-Agent") or [""])[0]
        hits[(req.get("host") or "?", path)].append((e.get("ts") or 0, browser(ua)))
    if not hits:
        print(f"no 404 pages in the last {hours} h")
        return 0
    fmt = lambda t: time.strftime("%m-%d %H:%M", time.localtime(t))
    for (host, path), h in sorted(hits.items(), key=lambda kv: -len(kv[1])):
        h.sort()
        print(f"{len(h):4d}  {fmt(h[0][0])} .. {fmt(h[-1][0])}  {h[-1][1]:8s} {host}{path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
