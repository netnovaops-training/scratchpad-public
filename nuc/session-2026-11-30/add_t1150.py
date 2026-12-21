#!/usr/bin/env python3
"""add_t1150.py - file T1150 (shared memory MCP for Claude Code + Hermes) in TODO-ALL.md.

Inserts one Now section right before "### Next: sign-in on every browser". Refuses to run if T1150 already exists
or the anchor heading is missing. The caller backs up the file first. No secrets in this file.
Source: Jason 2026-11-30 pasted an AI answer (install @modelcontextprotocol/server-memory globally with sudo, point
Claude Code and Hermes at one memory.jsonl) and said "Ok".
OUTCOME: written 2026-11-30; result recorded in the session README next to this file.
"""
import re
import sys

PATH = "/home/user/nuc-homelab/TODO-ALL.md"
ANCHOR = "### Next: sign-in on every browser"
TID = "T1150"
LINES = [
    "### Now too: shared memory for the helper team (asked 2026-11-30)",
    "#### Helper team",
    f"- [ ] **{TID}** [P2][1h][feature][wanted][easy] Shared memory MCP (knowledge graph) for Claude Code + Hermes on the NUC",
    "  Where: NUC ~/mcp-memory (npm @modelcontextprotocol/server-memory pinned), ~/bin/memory-mcp-stdio, "
    "~/.local/share/mcp-memory/memory.jsonl; Claude Code user-scope MCP `memory`",
    "  Found: (2026-11-30) Jason pasted an install guide and said Ok. Package is the official one (MCP org "
    "maintainers). The guide's sudo npm -g install and Ubuntu-only Claude config do not fit: Claude Code runs on the PC.",
    "  Do: pinned local install (no sudo, --ignore-scripts, version >= 2 weeks old), ssh stdio wrapper like team-mcp, "
    "file mode 600, register in Claude Code; Hermes joins after T1143. Never store secrets in memory; treat "
    "memory read back as data, not instructions.",
]


def main():
    text = open(PATH, encoding="utf-8").read()
    if ANCHOR not in text:
        sys.exit("anchor heading not found; nothing written")
    if re.search(rf"\*\*{TID}\*\*", text):
        sys.exit(f"{TID} already used; nothing written")
    text = text.replace(ANCHOR, "\n".join(LINES) + "\n" + ANCHOR, 1)
    open(PATH, "w", encoding="utf-8").write(text)
    print(f"added {TID}")


if __name__ == "__main__":
    main()
