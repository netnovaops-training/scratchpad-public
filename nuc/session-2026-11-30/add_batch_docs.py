#!/usr/bin/env python3
"""add_batch1130.py - file the 2026-11-30 security + reliability batch as T1111-T1138 in TODO-ALL.md.

Inserts one Now section right before "### Next: sign-in on every browser". Refuses to run if any of the ids
already exist (no duplicates) or the anchor heading is missing. The caller backs up the file first.
Source: Jason's 11-30 request + the read-only NUC/PC scan the same night (plan file
pure-jumping-frog-of-f58e4971...md). No secrets in this file.
OUTCOME: written 2026-11-30; result recorded in the session README next to this file.
"""
import re
import sys

PATH = "/home/user/nuc-homelab/TODO-ALL.md"
ANCHOR = "### Next: sign-in on every browser"
F = "(2026-11-30 scan)"

ITEMS = [
    ("Documents", "[P2][2h][feature][wanted][medium]",
     "One document-to-PDF service for everything: Gotenberg on the Pi too, one API every script and skill uses",
     "NUC already runs gotenberg + gotenberg-web; Pi 5 (arm64); skills that make PDFs",
     f"{F} Jason (Brave answer on the best cheap document API): make this how PDFs and documents are generated.",
     "Gotenberg (free, LibreOffice + Chromium, arm64 image) on the Pi bound to 127.0.0.1/tailnet; one small client script; point PDF skills at it; test docx/xlsx/pptx/html/md to PDF."),
    ("Documents", "[P2][1h][feature][necessary][easy]",
     "Pi share USB drive: a safe way to empty it (age-based clean + a button), never delete outside /srv/sharedrive",
     "Pi /srv/sharedrive, D:/scratchpad/tools/sharedrive/publish.ps1",
     f"{F} Jason: the USB drive needs a way to be emptied.",
     "Script with literal root, dry-run first, move to a 30-day trash, keep a list; optional page button behind sign-in."),
    ("Helper team", "[P3][30m][feature][optional][easy]",
     "Use the team MCP server from Cursor too",
     "Cursor MCP config (~/.cursor/mcp.json) -> ssh -T server@100.64.0.10 /home/user/bin/team-mcp-stdio",
     f"{F} Jason: we can use Cursor for the MCP server.",
     "Add the same ssh stdio entry in Cursor; test usage + todo_read."),
    ("Cloudflare edge", "[P3][2h][plan][optional][medium]",
     "Decide: Cloudflare WARP/Mesh vs Tailscale for private device access",
     "developers.cloudflare.com/mesh, pkg.cloudflareclient.com (WARP client)",
     f"{F} Jason shared the Mesh + WARP links with the Zero Trust team soft-breeze-d754.",
     "Compare with Tailscale (works today, ACLs in T1130): keep one private network, not two. Ask before installing WARP anywhere."),
]


def main():
    text = open(PATH, encoding="utf-8").read()
    if ANCHOR not in text:
        sys.exit("anchor heading not found; nothing written")
    first = 1146
    ids = [f"T{first + i}" for i in range(len(ITEMS))]
    clash = [t for t in ids if re.search(rf"\*\*{t}\*\*", text)]
    if clash:
        sys.exit(f"ids already used: {clash}; nothing written")
    out = ["### Now too: documents, Cursor, Cloudflare mesh (asked 2026-11-30)"]
    section = None
    for tid, (sec, tags, title, where, found, do) in zip(ids, ITEMS):
        if sec != section:
            out.append(f"#### {sec}")
            section = sec
        out.append(f"- [ ] **{tid}** {tags} {title}")
        out.append(f"  Where: {where}")
        out.append(f"  Found: {found}")
        out.append(f"  Do: {do}")
    block = "\n".join(out) + "\n"
    text = text.replace(ANCHOR, block + ANCHOR, 1)
    open(PATH, "w", encoding="utf-8").write(text)
    print(f"added {ids[0]}-{ids[-1]} ({len(ids)} items)")


if __name__ == "__main__":
    main()
