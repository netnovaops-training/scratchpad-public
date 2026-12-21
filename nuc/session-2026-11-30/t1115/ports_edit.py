#!/usr/bin/env python3
"""ports_edit.py add-local|drop-lan - move NUC app ports off the LAN (T1111 + T1115, 2026-11-30).

Jason 11-30: Portainer agent tailnet only (yes); no TV plays Jellyfin on the LAN (no), so close every app port.
add-local: next to each LAN bind of paperless-proxy 8000, find 8087, intake 8100, jellyfin 8096, add the same
           port on 127.0.0.1 (NUC Caddy then points there). Safe: nothing is removed.
drop-lan:  remove those LAN binds and the portainer-agent LAN bind 192.168.1.86:9001 (its tailnet bind stays).
Edits ~/nuc-homelab/docker-compose.yml in place; the caller backs it up first and validates with `dc config -q`.
OUTCOME: see T1115 Review in TODO-ALL.md.
"""
import sys

PATH = "/home/user/nuc-homelab/docker-compose.yml"
APPS = ['"192.168.1.86:8000:80"', '"192.168.1.86:8087:8000"', '"192.168.1.86:8100:8100"',
        '"192.168.1.86:8096:8096"']
PORTAINER = '"192.168.1.86:9001:9001"'
NOTE = "# T1115 (2026-11-30): loopback only; Caddy on this NUC is the only way in (LAN bind removed)."


def main():
    mode = sys.argv[1]
    lines = open(PATH, encoding="utf-8").read().split("\n")
    out, hits = [], 0
    for line in lines:
        s = line.strip()
        val = s[2:] if s.startswith("- ") else None
        if mode == "add-local" and val in APPS:
            out.append(line)
            ind = line[: len(line) - len(line.lstrip())]
            out.append(f"{ind}{NOTE}")
            out.append(f'{ind}- "127.0.0.1:{val.split(":", 1)[1]}')
            hits += 1
            continue
        if mode == "drop-lan" and val in APPS + [PORTAINER]:
            hits += 1
            continue
        out.append(line)
    want = 4 if mode == "add-local" else 5
    if hits != want:
        sys.exit(f"{mode}: matched {hits}, expected {want}; nothing written")
    open(PATH, "w", encoding="utf-8").write("\n".join(out))
    print(f"{mode}: {hits} lines")


if __name__ == "__main__":
    main()
