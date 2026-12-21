#!/usr/bin/env python3
"""caddy_remove_jun.py - 2026-12-02: take every Robin page and the garden catalogue off the website.

Jason: "Remove all garden catalog backups and juns information from my website. All of it and everything,
do not confirm, do it all. Except the work I did and keep a github copy of it to show proof."
Removes from ~/nuc-homelab/web/Caddyfile.nuc: /robin/* and /robin/agent/* (Robin's page), the /robin redirects and
landing-map line, /robin/library, Robin's guest id in the mental-health shelf gate, Robin's Gitea mapping, the /garden/*
library (Robin's catalogue), the /us page (Jason + Robin), and the comments that described them.
Each piece must match exactly once or nothing is written. Run on the NUC; then validate + reload (shell wrapper).
OUTCOME: see the session README, "Robin removal".
"""
import re
import sys

F = "/home/user/nuc-homelab/web/Caddyfile.nuc"
s = open(F, encoding="utf-8").read()


def cut(old, new=""):
    """Replace one exact piece; refuse unless it occurs exactly once."""
    global s
    n = s.count(old)
    if n != 1:
        sys.exit(f"refused: piece found {n} times: {old[:80]!r}")
    s = s.replace(old, new)


def cut_block(start, end_marker):
    """Remove from the line starting with `start` up to (not including) the first line equal to `end_marker`."""
    global s
    i = s.find(start)
    if i < 0 or s.count(start) != 1:
        sys.exit(f"refused: block start not unique: {start[:80]!r}")
    j = s.find(end_marker, i)
    if j < 0:
        sys.exit(f"refused: block end not found after {start[:60]!r}")
    s = s[:i] + s[j:]


cut("\tredir /robin/notes /robin/ 302\n\tredir /robin/notes/ /robin/ 302\n")
cut("\t\t\t\tguest-robin-3-f874df27@invite.local /robin/\n")
cut(" /robin/library /robin/library/", "")
cut("# MENTAL-HEALTH GUIDES: Jason, Robin, Casey and Mom only", "# MENTAL-HEALTH GUIDES: Jason, Casey and Mom only")
s_before = s.count("|guest\\-robin\\-2\\-48760e06@invite\\.local")
if s_before != 2:
    sys.exit(f"refused: health-gate robin id found {s_before} times")
s = s.replace("|guest\\-robin\\-2\\-48760e06@invite\\.local", "")
cut("shelves are on it, never \"My shelf\" or Robin's shelves.", "shelves are on it, never \"My shelf\".")
cut("# --- The family pages (2026-11-02): Brandon's sample page, Robin, Mom ---",
    "# --- The family pages (2026-11-02): Brandon's sample page, Mom ---")
# Robin's page: from its comment to Mom's link comment.
cut_block("\t# Robin: Jason only until Robin has a household account;", "\t# Mom's no-sign-in link (2026-11-28")
cut('\t\t\t\t"user6@example.com" "Robin"\n')
cut('Gitea\'s usernames here are "Jason" and "Robin"; the', 'Gitea\'s username here is "Jason"; the')
# The garden review comments (no live directives) and the project-page note.
cut_block("\t# --- the garden's second pass ---", "\t# T0057 2026-11-27: /welcome is served")
cut_block("\t# /us: \"FOR EACH OTHER\"", "\t# --- saved citations, /cite/")
cut_block("\t# --- Robin's garden library, /garden/", "\t# --- /money -> Actual Budget")
cut_block("\tredir /us /us/ 308\n", "\t# /circulation: THE CIRCULATION DESK")
cut("# Private data (Robin's data, vendor photos): nothing here is public.",
    "# Private data (vendor photos): nothing here is public.")
left = [l for l in s.splitlines() if re.search(r"(?i)\bjun\b|guest-robin|/garden|/us/", l) and not l.lstrip().startswith("#")]
open(F, "w", encoding="utf-8").write(s)
print("written; live lines still naming robin/garden/us:", len(left))
for l in left:
    print("  ", l.strip()[:140])
