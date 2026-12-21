#!/usr/bin/env python3
"""Swap the front page (/) from the PC's Rust landing app (old portfolio page) to the static page in
web/public/landing/. Run ON THE NUC:  python3 swap.py CADDYFILE
Replaces only the `handle / { ... }` block of the example.org:8543 site. Writes the file in
place (same inode: the Caddy container bind-mounts it). /portfolio is untouched and keeps serving the
old page from the PC, so the new page's "Work portfolio" link works.
Refuses (exit 1, file untouched) unless exactly one such block exists and it is the PC proxy.
Outcome 2026-11-24: dry-run on a copy of the live Caddyfile, then `caddy validate` in caddy-nuc: Valid."""
import sys

NEW = """\thandle / {
\t\t# 2026-11-24 landing redesign: the front page is a static file on the NUC (web/public/landing/),
\t\t# no script, so the CSP allows no script and no inline style. Old page: still at /portfolio (PC).
\t\t# Rollback: PC D:/scratchpad/nuc/landing/README.md (backup in ~/archive/2026-11-24/landing-swap/).
\t\theader Content-Security-Policy "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'; object-src 'none'"
\t\theader Permissions-Policy "camera=(), microphone=(), geolocation=(), payment=(), usb=(), browsing-topics=()"
\t\theader Cache-Control "no-cache"
\t\troot * /srv/public/landing
\t\trewrite * /index.html
\t\tfile_server
\t}"""


def main():
    path = sys.argv[1]
    with open(path, encoding="utf-8") as f:
        text = f.read()
    marker = "\n\thandle / {\n"
    if text.count(marker) != 1:
        sys.exit(f"refused: {text.count(marker)} 'handle / {{' blocks, expected 1")
    start = text.index(marker) + 1
    end = text.index("\n\t}\n", start) + len("\n\t}")
    old = text[start:end]
    if "reverse_proxy https://192.168.1.100" not in old or "T0106" not in old:
        sys.exit("refused: the handle / block is not the expected PC proxy (already swapped?)")
    with open(path, "r+", encoding="utf-8") as f:   # r+ then truncate: same inode
        f.seek(0)
        f.write(text[:start] + NEW + text[end:])
        f.truncate()
    print(f"swapped: replaced {old.count(chr(10)) + 1} lines with {NEW.count(chr(10)) + 1}")


if __name__ == "__main__":
    main()
