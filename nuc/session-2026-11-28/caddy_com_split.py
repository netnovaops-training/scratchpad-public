#!/usr/bin/env python3
"""caddy_com_split.py - T1082 step 1: give every example app a .com twin without copying its config.

What it does (reads one Caddyfile, writes a NEW file; never edits in place):
  For each top-level site block whose addresses are example.org:8543 or
  <name>.home.example.net:8543, the block body becomes a snippet `(site_<name>)` in which
  the old host names are replaced by snippet arguments:
      example.org          -> {args[0]}   (main site)
      <name>.home.example.net -> <name>.{args[1]}
  Then two small blocks import it:
      <old addresses>                            { import site_<name> example.org home.example.net }
      http://<new names>:8545  (bind 127.0.0.1)  { import site_<name> example.com example.com }
  So the old names behave exactly as before, and each app's rules live in ONE place for both names.
  The .com side is plain http on localhost:8545, reached only through the Cloudflare Tunnel (T1080).

Left alone on purpose: comment lines (text only), the :9443/:9444/:9445 port sites (PC apps, need their
own .com names: open question on T1082), every block that is not a example name.

Usage: caddy_com_split.py <in Caddyfile> <out Caddyfile>   -> prints one line per converted block.
OUTCOME 2026-11-28: 27 blocks converted; caddy validate OK; adapted JSON for :8543/:9444/:9445 identical to before (only extra loggers for the .com twins); live reload OK, old names answer as before, test.example.com 200 over the tunnel.
"""
import re
import sys

OLD_MAIN = "example.org"
OLD_SUB = "home.example.net"
NEW = "example.com"
ADDR = re.compile(r"^(?:https?://)?([a-z0-9.-]+):8543$")


def convertible(header: str):
    """Return [(old_addr, host)] if every address in a block header is a example name on :8543, else None."""
    addrs = [a.strip() for a in header.rstrip("{").split(",") if a.strip()]
    out = []
    for a in addrs:
        m = ADDR.match(a)
        if not m:
            return None
        host = m.group(1)
        if host != OLD_MAIN and not host.endswith("." + OLD_SUB):
            return None
        out.append((a, host))
    return out or None


def new_host(host: str) -> str:
    """Old host name -> its .com name."""
    return NEW if host == OLD_MAIN else host[: -len(OLD_SUB)] + NEW


def to_args(line: str) -> str:
    """Swap the old names in one config line (not a comment) for the snippet arguments."""
    if line.lstrip().startswith("#"):
        return line
    line = re.sub(r"([a-z0-9-]+)\." + re.escape(OLD_SUB) + r"(?![a-z0-9.-])", r"\1.{args[1]}", line)
    # The :9443/9444/9445 port sites stay on the old main name (they are not on the tunnel yet).
    line = re.sub(re.escape(OLD_MAIN) + r"(?!:94\d\d)(?![a-z0-9.-])", "{args[0]}", line)
    return line


def main(src: str, dst: str) -> None:
    lines = open(src, encoding="utf-8").read().split("\n")
    out, i, done = [], 0, 0
    while i < len(lines):
        line = lines[i]
        conv = convertible(line) if re.match(r"^[^\s#(].*\{\s*$", line) else None
        if not conv:
            out.append(line)
            i += 1
            continue
        j = i + 1
        while lines[j] != "}":          # top-level blocks close with "}" in column 0 in this file
            j += 1
        body = lines[i + 1 : j]
        name = conv[0][1].split(".")[0] if conv[0][1] != OLD_MAIN else "main"
        snip = f"site_{name}"
        out.append(f"({snip}) {{")
        out.extend(to_args(b) for b in body)
        out.append("}")
        out.append(line)
        out.append(f"\timport {snip} {OLD_MAIN} {OLD_SUB}")
        out.append("}")
        news = ", ".join(f"http://{new_host(h)}:8545" for _, h in conv)
        out.append(f"{news} {{")
        out.append("\tbind 127.0.0.1")
        out.append(f"\timport {snip} {NEW} {NEW}")
        out.append("}")
        print(f"{snip}: {', '.join(h for _, h in conv)} -> {news}")
        done += 1
        i = j + 1
    open(dst, "w", encoding="utf-8").write("\n".join(out))
    print(f"converted {done} blocks")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
