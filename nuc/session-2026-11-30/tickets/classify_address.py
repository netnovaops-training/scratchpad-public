#!/usr/bin/env python3
"""classify_address.py - DRY RUN: suggest an Address (tree path) for every open ticket that has none.

Ticket: P2-OPS-ticket-system-v2-parts-1-n, part "sort every open ticket into domain > subdomain > page".
Usage: python3 classify_address.py [--apply FILE]
  no args       print a TSV (name, suggested address, rule) to stdout; changes nothing
  --apply FILE  set the Address of every row in FILE (the TSV, after Jason reviewed/edited it)
Rules are keyword -> address, first match wins; unmatched tickets fall back to "<machine> > <first Area word>".
OUTCOME: first dry run 2026-12-06; counts in the session README.
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import tickets_lib as tl  # noqa: E402
import tickets_v2 as tv  # noqa: E402

SITE = "example.com"
# (regex on name + title + area, address). Order matters: specific before general.
RULES = [
    (r"\babyss\b", f"{SITE} > abyss"),
    (r"novashare|\bdrop\b|intake|atomic", f"{SITE} > drop (Novashare)"),
    (r"sign[- ]?in|sign[- ]?out|passkey|oidc|auth-nuc|\bauth\b|invite", f"{SITE} > sign-in (auth)"),
    (r"/todo|ticket|autopilot|done-log", f"{SITE} > todo (tickets)"),
    (r"\bwall\b|home page|root page|welcome", f"{SITE} > / (home)"),
    (r"\bdj\b|owncast", f"{SITE} > dj"),
    (r"tandoor|recipe|kitchen", f"{SITE} > tandoor"),
    (r"homebox", f"{SITE} > homebox"),
    (r"jellyfin|audiobookshelf|kavita|\bmedia\b|\bbooks?\b", f"{SITE} > media"),
    (r"nextcloud|\bcloud\b", f"{SITE} > cloud"),
    (r"\bstudio\b", f"{SITE} > studio"),
    (r"msdee|\bdee\b|mom|print dammit", f"{SITE} > msdee (Mom)"),
    (r"garden|garden|weather|\bwv-", "Garden for All > weather + garden"),
    (r"budget|actual|money|broadview|simplefin", "Money > Actual budget"),
    (r"hermes|litellm|llm|ollama|gateway|\bmcp\b", "AI > gateway + helpers"),
    (r"career|resume|job", "Career"),
    (r"caddy|cloudflare|tunnel|duckdns|zapto|dns|tailscale|crowdsec|firewall|\bport", "Network"),
    (r"proton|pass-cli|\bpass\b|secret|token|password|\bkey\b|rotate|leak", "Accounts + secrets"),
    (r"kopia|backup|restore|rclone|vault|\bdump\b|copy", "Backups"),
    (r"\bnas\b|synology|dsm", "NAS"),
    (r"\bpi\b|pi 5|pi 4|raspberry", "Pi"),
    (r"github|gitea|\brepo\b|\bci\b|dependabot", "Code + repos"),
    (r"photo|pictures|immich", "Photos"),
    (r"docker|container|compose|update", "Containers"),
    (r"email|gmail|mail", "Email + alerts"),
    (r"loan|grid|isp|bill|payment", "Life admin"),
]
MACHINE = {"NUC": "NUC", "PC": "PC", "Pi": "Pi", "NAS": "NAS", "All": "All machines"}


def suggest(t):
    """(address, rule) for one ticket."""
    hay = f"{t['name']} {t['fields'].get('Title', '')} {t['fields'].get('Area', '')}".lower()
    for rx, addr in RULES:
        if re.search(rx, hay):
            return addr, rx
    env = t["fields"].get("Target Device / Env", "").split(" (")[0].split()[0:1]
    return MACHINE.get(env[0] if env else "", "Unsorted"), "fallback: machine"


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--apply":
        n = 0
        for line in pathlib.Path(sys.argv[2]).read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            name, addr = line.split("\t")[:2]
            tv.set_address(name, addr)
            n += 1
        print(f"set Address on {n} tickets")
        return
    print("# name\taddress\trule  (DRY RUN: nothing changed; edit column 2, then --apply this file)")
    for t in tl.all_tickets():
        if not t["fields"].get("Address"):
            addr, rule = suggest(t)
            print(f"{t['name']}\t{addr}\t{rule}")


if __name__ == "__main__":
    main()
