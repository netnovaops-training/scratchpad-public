#!/usr/bin/env python3
"""caddy_old_names_redirect.py - T1082/T1085 (2026-11-28): the old names send people to the .com.

Jason 2026-11-28: "https://abyss.home.example.net/album/ still points to ddns server". After the sign-in moved
to example.com, every old-name site block (`<old> { import site_<x> <old main> <old sub> }`, made by
caddy_com_split.py) becomes a permanent redirect to the same path on its .com twin (308 keeps POST bodies).

Kept on the old names for now (they log in through the household OIDC issuer, still on zapto; they move with
T1081 step B, one app at a time):
    subdomains  tandoor, homebox, media (Jellyfin), money (Actual)
    main site   /auth/oidc/*  /read/* (Kavita)  /pdf/* (Stirling)  /audiobookshelf/*
Each redirect shows in Caddy's access log (status 308, X-Moved-To header); T1085 reads that for the old-invite alert.

Usage: caddy_old_names_redirect.py <in> <out>
OUTCOME 2026-11-28: 23 blocks redirect; validate OK; live: abyss/drop/main old names 308 to the same path on .com (query kept); zapto /auth/oidc discovery still 200 on zapto; tandoor/read stay on old names.
"""
import re
import sys

KEEP_SUBS = {"tandoor", "homebox", "media", "money"}
MAIN_KEEP = ["/auth/oidc/*", "/read/*", "/read", "/pdf/*", "/pdf", "/audiobookshelf/*", "/audiobookshelf"]
SNIPPET = """
# T1085 (2026-11-28): an old name sends the visitor to the same path on the .com. 308 keeps the method and body.
(moved) {
	header X-Moved-To "{args[0]}"
	redir https://{args[0]}{uri} 308
}
"""


def main(src, dst):
    s = open(src, encoding="utf-8").read()
    n = 0
    block = re.compile(r"^((?:[a-z0-9-]+\.)?example\.(?:zapto\.org|duckdns\.org):8543) \{\n"
                       r"\timport (site_[a-z0-9_]+) example\.zapto\.org example\.duckdns\.org\n\}$", re.M)

    def swap(m):
        nonlocal n
        addr, snip = m.group(1), m.group(2)
        host = addr.split(":")[0]
        name = snip[len("site_"):]
        if name in KEEP_SUBS:
            return m.group(0)
        n += 1
        if host == "example.org":
            keep = " ".join(MAIN_KEEP)
            # redir sorts before handle in Caddy, so everything except the kept paths leaves first
            return (f"{addr} {{\n\t@go not path {keep}\n\tredir @go https://example.com{{uri}} 308\n"
                    f"\timport {snip} example.org home.example.net\n}}")
        new = host.replace("home.example.net", "example.com")
        return f"{addr} {{\n\timport moved {new}\n}}"

    s = block.sub(swap, s)
    anchor = "# Shared hardening applied to every site below.\n"
    assert s.count(anchor) == 1 and "(moved)" not in s
    s = s.replace(anchor, SNIPPET.lstrip("\n") + "\n" + anchor)
    open(dst, "w", encoding="utf-8").write(s)
    print(f"redirected blocks: {n}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
