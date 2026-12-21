#!/usr/bin/env python3
"""add_t1151.py - file T1151-T1152 and an "exposure first" order in TODO-ALL.md (asked 2026-11-30).

Jason decided (T1149): Tailscale for private, Cloudflare for public, no WARP; keep his own encryption. He said
"that also needs to be a priority because I'm exposed", so the new items are P1 and a short ordered list of the
open exposure items goes at the top of the new section. Inserts before "### Next: sign-in on every browser".
Refuses if T1151 exists or the anchor is missing. Caller backs up the file first. No secrets in this file.
OUTCOME: written 2026-11-30; result recorded in the session README next to this file.
"""
import re
import sys

PATH = "/home/user/nuc-homelab/TODO-ALL.md"
ANCHOR = "### Next: sign-in on every browser"
LINES = [
    "### NOW FIRST: close exposure (Jason 2026-11-30: \"I'm exposed\")",
    "Order: T1111 Portainer agent off the LAN -> T1115 app ports skip sign-in on LAN -> T1132 NAS off the internet "
    "-> T1126 Cloudflare Access in front of public pages -> T1130 Tailscale ACL -> T1151 Control D DNS -> "
    "T1152 share drive encrypted -> T1113 old DDNS names.",
    "Rule (T1149 decision): private things (NAS, files, budget, MCP, SSH) only on Tailscale, never behind "
    "Cloudflare (Cloudflare decrypts what passes through it). Public pages only through Cloudflare. No WARP.",
    "#### Private network",
    "- [ ] **T1151** [P1][30m][security][necessary][easy][rec] Control D as DNS for every Tailscale device "
    "(network-wide filtering without router access)",
    "  Where: Tailscale admin -> DNS -> global nameservers (Control D profile resolver IPs), Override local DNS on",
    "  Found: (2026-11-30) upstream router forces 1.1.1.1 + AdGuard; Jason already pays for Control D.",
    "  Do: add the profile's resolver IPs as global nameservers; keep MagicDNS; test a blocked domain from phone, "
    "PC, Pi; note the Android one-VPN-slot limit (Proton VPN vs Tailscale, see T1136).",
    "- [ ] **T1152** [P1][1h][security][necessary][medium][rec] Encrypt the Pi share drive with Jason's own key "
    "before anything leaves the house",
    "  Where: Pi /srv/sharedrive, D:/scratchpad/tools/sharedrive/publish.ps1, backups that go off-site",
    "  Found: (2026-11-30) Jason wants to keep encrypting his own data; Cloudflare can read tunnel traffic.",
    "  Do: pick age or rclone crypt; key in Proton Pass only; encrypt shared/backup copies; test decrypt on "
    "another device; pairs with T1147 (emptying the drive).",
]


def main():
    text = open(PATH, encoding="utf-8").read()
    if ANCHOR not in text:
        sys.exit("anchor heading not found; nothing written")
    if re.search(r"\*\*T1151\*\*", text):
        sys.exit("T1151 already used; nothing written")
    text = text.replace(ANCHOR, "\n".join(LINES) + "\n" + ANCHOR, 1)
    open(PATH, "w", encoding="utf-8").write(text)
    print("added T1151-T1152 + exposure order")


if __name__ == "__main__":
    main()
